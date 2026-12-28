"""恩尼格玛密码机的转子、反射器与插线板基础数据。

数据取自德国陆军 Enigma I / M3 的公开技术资料。
转子接线以 26 个字母表示，第 i 个字符表示「输入字母表中第 i 个字母时，
转子本体把它连到哪个字母」。
"""

# 军用转子 I-V 用于 Enigma I / M3，VI-VIII 为后期海军型号，notch 为双缺口
# Beta / Gamma 是 M4 的第四只（希腊）转子：没有缺口，永不参与步进
ROTORS = {
    "I": {"wiring": "EKMFLGDQVZNTOWYHXUSPAIBRCJ", "notch": "Q"},
    "II": {"wiring": "AJDKSIRUXBLHWTMCQGZNPYFVOE", "notch": "E"},
    "III": {"wiring": "BDFHJLCPRTXVZNYEIWGAKMUSQO", "notch": "V"},
    "IV": {"wiring": "ESOVPZJAYQUIRHXLNFTGKDCMWB", "notch": "J"},
    "V": {"wiring": "VZBRGITYUPSDNHLXAWMJQOFECK", "notch": "Z"},
    "VI": {"wiring": "JPGVOUMFYQBENHZRDKASXLICTW", "notch": "ZM"},
    "VII": {"wiring": "NZJHGRCXMYSWBOUFAIVLPEKQDT", "notch": "ZM"},
    "VIII": {"wiring": "FKQHTLXOCBJSPDZRAMEWNIUYGV", "notch": "ZM"},
    "Beta": {"wiring": "LEYJVCNIXWPBQMDRTAKZGFUHOS", "notch": ""},
    "Gamma": {"wiring": "FSOKANUERHMBTIYCWLQPZXVGJD", "notch": ""},
}

# 缺口为空（notch 为 ""）的转子即 M4 的希腊转子，只能装在四转子机的最左侧
GREEK_ROTORS = tuple(name for name, cfg in ROTORS.items() if not cfg["notch"])

# Enigma I 只用 I-V；M4 的步进转子从 I-VIII 中选三只
ROTOR_POOL_M3 = ("I", "II", "III", "IV", "V")
ROTOR_POOL_M4 = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII")

REFLECTORS = {
    "A": "EJMZALYXVBWFCRQUONTSPIKHGD",
    "B": "YRUHQSLDPXNGOKMIEBFZCWVJAT",
    "C": "FVPJIAOYEDRZXWGCTKUQSBNMHL",
    # 海军 M4 用的薄反射器 B（Thin B），接线与 B 相同、但装在薄盘上以容纳第四只转子
    "B-Thin": "ENKQAUYWJICOPBLMDXZVFTHRGS",
    "C-Thin": "RDOBJNTKVEHMLFCWZAXGYIPSUQ",
}

# 薄反射器只出现在 M4（四转子）上
THIN_REFLECTORS = ("B-Thin", "C-Thin")

ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
