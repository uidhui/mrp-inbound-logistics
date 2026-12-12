"""数据加载与校验：从 data/ 目录读取 CSV，构造统一的 Dataset。

所有业务参数都来自 CSV 文件，代码中不硬编码任何数值。要换一套数据，
只需替换 data/ 目录下的文件，无需改动 Python 代码。
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

from ..domain.bom import BomGraph
from ..domain.models import (
    BomLink,
    Item,
    ItemType,
    LogisticsParams,
    LotRule,
    MpsRecord,
    Supplier,
)


class DataError(ValueError):
    """数据文件缺失、字段缺失或取值非法。"""


@dataclass
class Dataset:
    """一次加载得到的全部输入数据。"""

    items: dict[str, Item] = field(default_factory=dict)
    bom: list[BomLink] = field(default_factory=list)
    mps: list[MpsRecord] = field(default_factory=list)
    suppliers: dict[str, Supplier] = field(default_factory=dict)
    logistics: LogisticsParams | None = None

    @property
    def bom_graph(self) -> BomGraph:
        return BomGraph(self.bom, set(self.items))

    def component_items(self) -> list[Item]:
        """所有采购件。"""
        return [item for item in self.items.values() if item.item_type is ItemType.COMPONENT]


def _read_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise DataError(f"数据文件不存在：{path}")
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise DataError(f"数据文件为空或缺少表头：{path}")
        rows = []
        for line_no, row in enumerate(reader, start=2):
            cleaned = {key: (value or "").strip() for key, value in row.items()}
            if not any(cleaned.values()):
                continue
            rows.append({"_line": str(line_no), **cleaned})
        return rows


def _require(row: dict[str, str], field_name: str, path: Path) -> str:
    value = row.get(field_name, "")
    if value == "":
        raise DataError(f"{path.name} 第 {row['_line']} 行缺少字段 {field_name!r}")
    return value


def _to_int(row: dict[str, str], field_name: str, path: Path) -> int:
    raw = _require(row, field_name, path)
    try:
        return int(raw)
    except ValueError as exc:
        raise DataError(
            f"{path.name} 第 {row['_line']} 行字段 {field_name!r} 需要整数，实际为 {raw!r}"
        ) from exc


def _to_float(row: dict[str, str], field_name: str, path: Path) -> float:
    raw = _require(row, field_name, path)
    try:
        return float(raw)
    except ValueError as exc:
        raise DataError(
            f"{path.name} 第 {row['_line']} 行字段 {field_name!r} 需要数值，实际为 {raw!r}"
        ) from exc


def load_items(path: Path) -> dict[str, Item]:
    """加载物料主数据。"""
    items: dict[str, Item] = {}
    for row in _read_rows(path):
        item_id = _require(row, "item_id", path)
        if item_id in items:
            raise DataError(f"{path.name} 第 {row['_line']} 行物料 {item_id!r} 重复定义")
        try:
            item_type = ItemType(_require(row, "item_type", path))
            lot_rule = LotRule(_require(row, "lot_rule", path))
        except ValueError as exc:
            raise DataError(f"{path.name} 第 {row['_line']} 行取值非法：{exc}") from exc
        items[item_id] = Item(
            item_id=item_id,
            name=_require(row, "name", path),
            item_type=item_type,
            uom=_require(row, "uom", path),
            lead_time_weeks=_to_int(row, "lead_time_weeks", path),
            lot_rule=lot_rule,
            lot_size=_to_int(row, "lot_size", path),
            safety_stock=_to_int(row, "safety_stock", path),
            initial_inventory=_to_int(row, "initial_inventory", path),
        )
    if not items:
        raise DataError(f"{path.name} 中没有任何物料")
    return items


def load_bom(path: Path, items: dict[str, Item]) -> list[BomLink]:
    """加载 BOM 关系。"""
    links: list[BomLink] = []
    for row in _read_rows(path):
        parent_id = _require(row, "parent_id", path)
        child_id = _require(row, "child_id", path)
        for item_id in (parent_id, child_id):
            if item_id not in items:
                raise DataError(
                    f"{path.name} 第 {row['_line']} 行引用了不存在的物料 {item_id!r}"
                )
        links.append(
            BomLink(
                parent_id=parent_id,
                child_id=child_id,
                qty_per=_to_int(row, "qty_per", path),
            )
        )
    if not links:
        raise DataError(f"{path.name} 中没有任何 BOM 关系")
    return links


def load_mps(path: Path, items: dict[str, Item]) -> list[MpsRecord]:
    """加载主生产计划。"""
    records: list[MpsRecord] = []
    for row in _read_rows(path):
        week = _to_int(row, "week", path)
        quantity = _to_int(row, "R1", path)
        if "R1" not in items:
            raise DataError(f"{path.name} 引用了不存在的成品 R1")
        records.append(MpsRecord(week=week, item_id="R1", quantity=quantity))
    if not records:
        raise DataError(f"{path.name} 中没有任何需求记录")
    return sorted(records, key=lambda record: record.week)


def load_suppliers(path: Path, items: dict[str, Item]) -> dict[str, Supplier]:
    """加载供应商发运参数。"""
    suppliers: dict[str, Supplier] = {}
    for row in _read_rows(path):
        item_id = _require(row, "item_id", path)
        if item_id not in items:
            raise DataError(f"{path.name} 第 {row['_line']} 行供应商对应的物料 {item_id!r} 不存在")
        if item_id in suppliers:
            raise DataError(f"{path.name} 第 {row['_line']} 行物料 {item_id!r} 的供应商重复定义")
        suppliers[item_id] = Supplier(
            item_id=item_id,
            supplier_id=_require(row, "supplier_id", path),
            ship_lead_time_weeks=_to_int(row, "ship_lead_time_weeks", path),
            min_batch=_to_int(row, "min_batch", path),
            max_batch=_to_int(row, "max_batch", path),
        )
    return suppliers


def load_logistics(path: Path) -> LogisticsParams:
    """加载入厂物流参数（键值形式，一行一个参数）。"""
    values: dict[str, float] = {}
    for row in _read_rows(path):
        key = _require(row, "param", path)
        values[key] = _to_float(row, "value", path)
    required = {
        "dock_count",
        "unload_time_mean",
        "unload_time_std",
        "arrival_delay_mean",
        "arrival_delay_std",
        "truck_capacity",
    }
    missing = required - set(values)
    if missing:
        raise DataError(f"{path.name} 缺少参数：{', '.join(sorted(missing))}")
    return LogisticsParams(
        dock_count=int(values["dock_count"]),
        unload_time_mean=values["unload_time_mean"],
        unload_time_std=values["unload_time_std"],
        arrival_delay_mean=values["arrival_delay_mean"],
        arrival_delay_std=values["arrival_delay_std"],
        truck_capacity=int(values["truck_capacity"]),
    )


def load_dataset(data_dir: str | Path = "data") -> Dataset:
    """加载 data/ 目录下的全部输入文件，并做跨文件一致性校验。"""
    base = Path(data_dir)
    items = load_items(base / "items.csv")
    bom = load_bom(base / "bom.csv", items)
    mps = load_mps(base / "mps.csv", items)
    suppliers = load_suppliers(base / "suppliers.csv", items)
    logistics = load_logistics(base / "logistics.csv")

    graph = BomGraph(bom, set(items))
    graph.validate()

    # 采购件应当都有供应商，否则模拟阶段会缺数据。
    missing_suppliers = [
        item.item_id for item in items.values() if item.item_type is ItemType.COMPONENT
    ]
    missing_suppliers = [item_id for item_id in missing_suppliers if item_id not in suppliers]
    if missing_suppliers:
        raise DataError(f"以下采购件缺少供应商参数：{', '.join(sorted(missing_suppliers))}")

    return Dataset(items=items, bom=bom, mps=mps, suppliers=suppliers, logistics=logistics)
