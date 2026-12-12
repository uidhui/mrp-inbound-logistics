"""BOM 图与低层码（low-level code）计算。

低层码是一个物料在 BOM 中出现的最深层次。MRP 必须按低层码从小到大
逐层展开：只有当一个物料所有父项的净需求都已算出后，才能汇总它的
毛需求。若按 BOM 层级（而不是低层码）展开，多父项共用件（本例中的
M1 驱动电机）会出现需求重复或遗漏。
"""

from __future__ import annotations

from collections import defaultdict, deque

from .models import BomLink


class BomError(ValueError):
    """BOM 结构错误：引用不存在的物料、重复边或存在循环。"""


class BomGraph:
    """由 BOM 关系构建的有向无环图。"""

    def __init__(self, links: list[BomLink], item_ids: set[str]) -> None:
        self._links: list[BomLink] = list(links)
        self._item_ids: set[str] = set(item_ids)
        self._children: dict[str, list[BomLink]] = defaultdict(list)
        self._parents: dict[str, list[BomLink]] = defaultdict(list)
        for link in self._links:
            self._children[link.parent_id].append(link)
            self._parents[link.child_id].append(link)

    # ------------------------------------------------------------------
    # 结构校验
    # ------------------------------------------------------------------
    def validate(self) -> None:
        """检查引用完整性、重复边与循环，失败时抛出 BomError。"""
        seen: set[tuple[str, str]] = set()
        for link in self._links:
            if link.parent_id not in self._item_ids:
                raise BomError(f"BOM 的父件 {link.parent_id!r} 不在物料表中")
            if link.child_id not in self._item_ids:
                raise BomError(f"BOM 的子件 {link.child_id!r} 不在物料表中")
            if link.qty_per <= 0:
                raise BomError(
                    f"BOM 关系 {link.parent_id}->{link.child_id} 的用量必须为正整数"
                )
            key = (link.parent_id, link.child_id)
            if key in seen:
                raise BomError(f"BOM 中存在重复关系 {link.parent_id}->{link.child_id}")
            seen.add(key)
        self._check_cycle()

    def _check_cycle(self) -> None:
        """深度优先三色标记检测环。"""
        white, grey, black = 0, 1, 2
        color: dict[str, int] = {item_id: white for item_id in self._item_ids}

        def visit(node: str, stack: list[str]) -> None:
            color[node] = grey
            for link in self._children[node]:
                child = link.child_id
                if color[child] == grey:
                    cycle = " -> ".join(stack + [child])
                    raise BomError(f"BOM 中存在循环：{cycle}")
                if color[child] == white:
                    visit(child, stack + [child])
            color[node] = black

        for item_id in self._item_ids:
            if color[item_id] == white:
                visit(item_id, [item_id])

    # ------------------------------------------------------------------
    # 图查询
    # ------------------------------------------------------------------
    def root_ids(self) -> list[str]:
        """没有父项的物料（BOM 的根），通常为成品。"""
        return sorted(item_id for item_id in self._item_ids if not self._parents[item_id])

    def children_of(self, item_id: str) -> list[BomLink]:
        """某物料的直接子件关系。"""
        return list(self._children[item_id])

    def parents_of(self, item_id: str) -> list[BomLink]:
        """某物料的直接父件关系。"""
        return list(self._parents[item_id])

    def low_level_codes(self) -> dict[str, int]:
        """计算每个物料的低层码：其在 BOM 中出现的最深层次。

        根物料低层码为 0；子件低层码 = max(所有父件低层码 + 1)。
        共用件因此会取到它所在的最高层号。
        """
        self.validate()
        code: dict[str, int] = {item_id: 0 for item_id in self._item_ids}
        queue: deque[str] = deque(self.root_ids())
        while queue:
            parent = queue.popleft()
            for link in self._children[parent]:
                candidate = code[parent] + 1
                if candidate > code[link.child_id]:
                    code[link.child_id] = candidate
                    queue.append(link.child_id)
        return code

    def levels(self) -> dict[int, list[str]]:
        """按低层码分组，便于逐层展开与展示。"""
        grouped: dict[int, list[str]] = defaultdict(list)
        for item_id, code in self.low_level_codes().items():
            grouped[code].append(item_id)
        return {code: sorted(ids) for code, ids in sorted(grouped.items())}
