# 一次性图片验证码，数字用独立笔画绘制，不在响应中放答案文本
import base64
import secrets

# 14 × 22 的圆角数字，避免依赖容器字体
DIGITS = (
    "M7 0C-2 0-2 22 7 22S16 0 7 0Z",
    "M2 5L8 0V22M2 22H14",
    "M0 5C2-4 16-1 13 7Q12 10 0 22H14",
    "M1 2Q6-1 12 1L6 10C19 8 15 27 0 20",
    "M11 22V0L0 15H15",
    "M13 0H2L1 10C17 3 19 28 0 20",
    "M12 0Q-1 3 1 16C2 25 15 24 14 15S1 8 1 15",
    "M0 0H14L4 22",
    "M7 10C-2 10-1 0 7 0S16 10 7 10C-2 10-3 22 7 22S16 10 7 10",
    "M2 22Q15 18 13 6C12-3 0-2 0 6S12 15 13 7",
)


def draw(answer: str) -> str:
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 44">',
        '<rect width="120" height="44" fill="#e5faf2"/>',
        '<g fill="none" stroke-linecap="round" stroke-linejoin="round">',
    ]
    for x in range(3):
        y = secrets.randbelow(34) + 5
        svg.append(f'<path d="M0 {y} Q{40 + x * 20} {44 - y} 120 {y}" stroke="#8ddbc5" stroke-width="1.4"/>')
    for index, digit in enumerate(answer):
        left = 12 + 27 * index + secrets.randbelow(4)
        top = 8 + secrets.randbelow(7)
        angle = secrets.randbelow(29) - 14
        ink = secrets.choice(("#056653", "#085e76", "#184a43", "#0d805e"))
        svg.append(
            f'<path transform="translate({left} {top}) rotate({angle} 7 11)" '
            f'd="{DIGITS[int(digit)]}" stroke="{ink}" stroke-width="3.3"/>'
        )
    svg.append("</g>")
    for _ in range(42):
        svg.append(f'<circle cx="{secrets.randbelow(120)}" cy="{secrets.randbelow(44)}" r=".8" fill="#4db39f"/>')
    svg.append("</svg>")
    return "data:image/svg+xml;base64," + base64.b64encode("".join(svg).encode()).decode()
