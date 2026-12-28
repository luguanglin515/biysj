"""恩尼格玛密码机核心仿真引擎。

设计要点：
1. 转子同时保存「窗口位置 position」与「环设置 ring」，两者独立可配；
2. 步进采用真实的双步进（double stepping）规则，而不是简单的进位；
3. 加密时同步输出完整信号路径（SignalStep 列表），供前端逐段高亮。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from .rotors import ALPHABET, GREEK_ROTORS, REFLECTORS, ROTORS, THIN_REFLECTORS


def _slot_names(count: int) -> List[str]:
    """按转子数量返回「左→右」的槽位标识，供信号路径标注。"""
    if count == 1:
        return ["right"]
    if count == 2:
        return ["left", "right"]
    if count == 3:
        return ["left", "middle", "right"]
    return ["left", "middle-inner", "middle-outer", "right"]


_SLOT_CN = {
    1: ["右"],
    2: ["左", "右"],
    3: ["左", "中", "右"],
    4: ["左", "中左", "中右", "右"],
}


def _to_index(ch: str) -> int:
    """字母转 0-25，非字母返回 -1。"""
    if len(ch) != 1:
        return -1
    o = ord(ch.upper())
    if 65 <= o <= 90:
        return o - 65
    return -1


def _to_char(i: int) -> str:
    return ALPHABET[i % 26]


class Rotor:
    """单个转子。

    位置语义说明：
    - position：转子窗口上显示的字母（0-25），用户能看到并拨动；
    - ring：环设置 Ringstellung（0-25），改变字母环相对转子本体的偏移；
    - 真正参与映射的内部偏移是 (position - ring) mod 26。
    """

    def __init__(self, name: str, position: int = 0, ring: int = 0):
        if name not in ROTORS:
            raise ValueError(f"未知转子：{name}")
        cfg = ROTORS[name]
        self.name = name
        self.wiring: List[int] = [_to_index(c) for c in cfg["wiring"]]
        self.inverse: List[int] = [0] * 26
        for i, w in enumerate(self.wiring):
            self.inverse[w] = i
        self.notches = [_to_index(c) for c in cfg["notch"]]
        self.position = position % 26
        self.ring = ring % 26

    # --- 状态 ---
    def advance(self) -> None:
        self.position = (self.position + 1) % 26

    def at_notch(self) -> bool:
        """当前是否处在缺口位置（决定下一次按键是否带动左侧转子）。

        缺口刻在字母环上，而窗口显示的正是字母环上的字母。Ringstellung 只是
        让字母环相对接线芯整体转过一个角度，缺口在字母环上的位置并没有变，
        因此触发与否只取决于窗口字母，与环设置无关。
        """
        return self.position in self.notches

    def reset(self, position: int = 0, ring: int = 0) -> None:
        self.position = position % 26
        self.ring = ring % 26

    # --- 映射 ---
    def shift(self) -> int:
        return (self.position - self.ring) % 26

    def forward(self, c: int) -> int:
        """信号自右向左穿过转子。"""
        s = self.shift()
        return (self.wiring[(c + s) % 26] - s) % 26

    def backward(self, c: int) -> int:
        """信号从反射器返回后自左向右穿过转子（走逆映射）。"""
        s = self.shift()
        return (self.inverse[(c + s) % 26] - s) % 26

    # --- 展示 ---
    def window_letter(self) -> str:
        return _to_char(self.position)

    def ring_letter(self) -> str:
        return _to_char(self.ring)


@dataclass
class SignalStep:
    """信号路径中的一段，供可视化使用。"""

    module: str          # 机器内部标识：plugboard / rotor / reflector / lampboard
    label: str           # 界面显示名，例如「转子 III」
    slot: Optional[str]  # left / middle / right，非转子为 None
    direction: str       # forward / backward / reflect / in / out
    input_char: str
    output_char: str

    def as_dict(self) -> Dict[str, object]:
        return {
            "module": self.module,
            "label": self.label,
            "slot": self.slot,
            "direction": self.direction,
            "input": self.input_char,
            "output": self.output_char,
        }


@dataclass
class StepInfo:
    """一次按键时的转子运动信息，用于双步进教学演示。"""

    before: List[str]
    after: List[str]
    moved: List[str]
    rotated: List[str] = field(default_factory=list)
    reason: str = ""

    def as_dict(self) -> Dict[str, object]:
        return {
            "before": self.before,
            "after": self.after,
            "moved": self.moved,
            "rotated": self.rotated,
            "reason": self.reason,
        }


class Enigma:
    """一台可加解密的恩尼格玛密码机。

    参数
    ----
    rotors: 从左到右的转子名称，例如 ("I", "II", "III")
    positions: 对应的窗口位置字母，例如 ("A", "A", "A")
    rings: 对应的环设置字母
    reflector: 反射器名称
    plugboard: 插线板配对，例如 {"A": "M", "M": "A"}
    """

    def __init__(
        self,
        rotors: Sequence[str] = ("I", "II", "III"),
        positions: Sequence[str] = ("A", "A", "A"),
        rings: Sequence[str] = ("A", "A", "A"),
        reflector: str = "B",
        plugboard: Optional[Dict[str, str]] = None,
    ):
        if len(rotors) not in (1, 2, 3, 4):
            raise ValueError("转子数量必须为 1 到 4")
        if not (len(rotors) == len(positions) == len(rings)):
            raise ValueError("转子、位置、环设置数量必须一致")
        for letter in list(positions) + list(rings):
            if _to_index(letter) < 0:
                raise ValueError(f"位置与环设置必须是单个字母：{letter}")
        if reflector not in REFLECTORS:
            raise ValueError(f"未知反射器：{reflector}")
        # M4 的机械约束：希腊转子只能装在四转子机最左侧，薄反射器也只属于 M4
        for i, name in enumerate(rotors):
            if name in GREEK_ROTORS and (len(rotors) != 4 or i != 0):
                raise ValueError("希腊转子 Beta/Gamma 只能作为四转子 M4 的最左侧转子")
        if reflector in THIN_REFLECTORS and len(rotors) != 4:
            raise ValueError("薄反射器 B-Thin / C-Thin 只用于四转子 M4")

        self.rotor_names = list(rotors)
        self.slot_names = _slot_names(len(rotors))
        self.reflector_name = reflector
        self.reflector_wiring = [_to_index(c) for c in REFLECTORS[reflector]]

        # 内部按左中右存储；加密从最右侧开始
        self.rotors: List[Rotor] = [
            Rotor(name, _to_index(pos), _to_index(ring))
            for name, pos, ring in zip(rotors, positions, rings)
        ]

        # 插线板统一成双向字典
        self.plugboard: Dict[int, int] = {}
        self.plug_pairs: List[str] = []
        if plugboard:
            for a, b in plugboard.items():
                ia, ib = _to_index(a), _to_index(b)
                if ia < 0 or ib < 0 or ia == ib:
                    raise ValueError(f"非法插线：{a}-{b}")
                # 允许传入双向字典，同一对出现两次时跳过
                if self.plugboard.get(ia) == ib and self.plugboard.get(ib) == ia:
                    continue
                if ia in self.plugboard or ib in self.plugboard:
                    raise ValueError(f"字母 {a} 或 {b} 已被占用")
                self.plugboard[ia] = ib
                self.plugboard[ib] = ia
                self.plug_pairs.append(f"{_to_char(ia)}{_to_char(ib)}")

    # ------------------------------------------------------------------
    # 状态
    # ------------------------------------------------------------------
    def positions(self) -> List[str]:
        return [r.window_letter() for r in self.rotors]

    def rings(self) -> List[str]:
        return [r.ring_letter() for r in self.rotors]

    def set_positions(self, values: Sequence[str]) -> None:
        if len(values) != len(self.rotors):
            raise ValueError("位置数量与转子数量不一致")
        for r, v in zip(self.rotors, values):
            r.position = _to_index(v) % 26

    def reset_positions(self, values: Sequence[str]) -> None:
        self.set_positions(values)

    def state(self) -> Dict[str, object]:
        return {
            "rotors": self.rotor_names,
            "positions": self.positions(),
            "rings": self.rings(),
            "reflector": self.reflector_name,
            "plugboard": list(self.plug_pairs),
        }

    # ------------------------------------------------------------------
    # 步进
    # ------------------------------------------------------------------
    def _step(self) -> StepInfo:
        """执行一次转子步进，返回双步进的判定过程。

        真实规则（以三转子为例，索引 0=左 1=中 2=右）：
        - 若中转子正处于缺口，则中转子与左转子同时前进（双步进）；
        - 否则若右转子正处于缺口，则中转子前进；
        - 无论哪种情况，右转子每次按键都前进。

        四转子（M4）时最左侧为不步进的希腊转子，步进机构只作用于其余三只，
        因此链式关系落在索引 1、2、3 之间；单/双转子机则退化为直接带动。
        """
        before = self.positions()
        n = len(self.rotors)
        cn = _SLOT_CN[n]
        moved: List[str] = []
        rotated: List[str] = []
        reason = ""

        if n >= 3:
            m = n - 2
            if self.rotors[m].at_notch():
                self.rotors[m].advance()
                self.rotors[m - 1].advance()
                moved = [cn[m], cn[m - 1]]
                rotated = [self.rotor_names[m], self.rotor_names[m - 1]]
                reason = (
                    f"{cn[m]}转子处于缺口位置，触发双步进："
                    f"{cn[m]}转子与{cn[m - 1]}转子同时前进"
                )
            elif self.rotors[-1].at_notch():
                self.rotors[m].advance()
                moved = [cn[m]]
                rotated = [self.rotor_names[m]]
                reason = f"右转子到达缺口，带动{cn[m]}转子前进"
        elif n == 2:
            if self.rotors[1].at_notch():
                self.rotors[0].advance()
                moved = [cn[0]]
                rotated = [self.rotor_names[0]]
                reason = "右转子到达缺口，带动左转子前进"

        self.rotors[-1].advance()
        moved.append(cn[-1])
        if not reason:
            reason = "单转子常规前进" if n == 1 else "仅右转子常规前进"

        return StepInfo(
            before=before,
            after=self.positions(),
            moved=moved,
            rotated=rotated,
            reason=reason,
        )

    # ------------------------------------------------------------------
    # 加密
    # ------------------------------------------------------------------
    def encrypt_char(self, ch: str, trace: bool = True, reflector: bool = True):
        """加密单个字符。

        返回 (输出字母, 路径步骤列表, 步进信息)。非字母字符原样透传，不步进。

        reflector=False 时跳过反射器与回程，只保留「插线板 → 转子（正向）→ 灯板」。
        这不是恩尼格玛的真实工作方式，仅用于实验五「有/无反射器」对照教学。
        """
        idx = _to_index(ch)
        if idx < 0:
            return ch, [], None

        step_info = self._step()
        path: List[SignalStep] = []

        # 1. 插线板（第 0 次：键盘侧）
        cur = self.plugboard.get(idx, idx)
        if trace:
            path.append(
                SignalStep("plugboard", "插线板", None, "in", _to_char(idx), _to_char(cur))
            )

        # 2. 三个转子自右向左（正映射）
        for i in range(len(self.rotors) - 1, -1, -1):
            rotor = self.rotors[i]
            nxt = rotor.forward(cur)
            if trace:
                path.append(
                    SignalStep(
                        "rotor",
                        f"转子 {rotor.name}",
                        self.slot_names[i],
                        "forward",
                        _to_char(cur),
                        _to_char(nxt),
                    )
                )
            cur = nxt

        # 3. 反射器
        if reflector:
            reflected = self.reflector_wiring[cur]
            if trace:
                path.append(
                    SignalStep(
                        "reflector",
                        f"反射器 {self.reflector_name}",
                        None,
                        "reflect",
                        _to_char(cur),
                        _to_char(reflected),
                    )
                )
            cur = reflected

            # 4. 三个转子自左向右（逆映射）
            for i in range(len(self.rotors)):
                rotor = self.rotors[i]
                nxt = rotor.backward(cur)
                if trace:
                    path.append(
                        SignalStep(
                            "rotor",
                            f"转子 {rotor.name}",
                            self.slot_names[i],
                            "backward",
                            _to_char(cur),
                            _to_char(nxt),
                        )
                    )
                cur = nxt
        elif trace:
            # 无反射器：信号不折返，也不经过逆映射
            path.append(
                SignalStep(
                    "no-reflector",
                    "无反射器（信号不折返）",
                    None,
                    "pass",
                    _to_char(cur),
                    _to_char(cur),
                )
            )

        # 5. 插线板（第 2 次：灯板侧）
        out = self.plugboard.get(cur, cur)
        if trace:
            path.append(
                SignalStep("plugboard", "插线板", None, "out", _to_char(cur), _to_char(out))
            )
            path.append(
                SignalStep("lampboard", "灯板", None, "lamp", _to_char(out), _to_char(out))
            )

        return _to_char(out), path, step_info

    def process(self, text: str, trace: bool = False, reflector: bool = True):
        """连续加密一段文本，只保留字母，返回密文与逐字符明细。"""
        result_chars: List[str] = []
        details: List[Dict[str, object]] = []

        for ch in text:
            if _to_index(ch) < 0:
                continue
            out, path, step = self.encrypt_char(ch, trace=trace, reflector=reflector)
            result_chars.append(out)
            if trace:
                details.append(
                    {
                        "input": ch.upper(),
                        "output": out,
                        "path": [p.as_dict() for p in path],
                        "step": step.as_dict() if step else None,
                    }
                )

        return "".join(result_chars), details


# ----------------------------------------------------------------------
# 便捷函数
# ----------------------------------------------------------------------
def parse_plugboard(spec: str) -> Dict[str, str]:
    """解析 "AM BK CX" 形式的插线板字符串。"""
    result: Dict[str, str] = {}
    used = set()
    for token in spec.replace(",", " ").split():
        if len(token) != 2:
            raise ValueError(f"插线对格式错误：{token}")
        a, b = token[0].upper(), token[1].upper()
        if _to_index(a) < 0 or _to_index(b) < 0:
            raise ValueError(f"插线对含非字母：{token}")
        if a == b:
            raise ValueError(f"插线对不能是同一个字母：{token}")
        if a in used or b in used:
            raise ValueError(f"字母重复插线：{token}")
        used.update((a, b))
        result[a] = b
        result[b] = a
    return result


def build_machine(config: Dict[str, object]) -> Enigma:
    """由前端传入的配置字典构造密码机。"""
    plug = config.get("plugboard") or {}
    if isinstance(plug, str):
        plug = parse_plugboard(plug)
    return Enigma(
        rotors=config.get("rotors", ("I", "II", "III")),
        positions=config.get("positions", ("A", "A", "A")),
        rings=config.get("rings", ("A", "A", "A")),
        reflector=config.get("reflector", "B"),
        plugboard=plug,
    )
