"""生成论文用示意图（分层架构、模块树、信号流程、攻击流程）。

用法：
    python tests/make_diagrams.py

做法：把示意图写成 HTML + CSS，用本机 Chrome 无头截图，输出
docs/thesis/figs/fig3-1-arch.png 等。比用绘图库画框图更好控制排版。
"""

from __future__ import annotations

import os
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FIGS = os.path.join(ROOT, "docs", "thesis", "figs")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

BASE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  background: #ffffff;
  font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
  color: #1a1a1a;
  padding: 0;
  width: __W__px;
}
.title { font-size: 15px; font-weight: 700; margin-bottom: 14px; letter-spacing: .5px; }
.mono { font-family: Consolas, "Courier New", monospace; }
"""

ARCH_BODY = """
<div class="stack">
  <div class="layer">
    <div class="tag">表现层</div>
    <div class="body">
      <div class="row">
        <span class="chip">总览</span><span class="chip">密码机</span><span class="chip">四转子</span>
        <span class="chip">拆解</span><span class="chip">实验</span><span class="chip">破解</span>
        <span class="chip">挑战</span><span class="chip">调查</span>
      </div>
      <div class="note">Vue 3 组合式 API ｜ Pinia 全局状态 ｜ 10 个可视化组件 ｜ 单页路由</div>
    </div>
  </div>
  <div class="arrow">HTTP / JSON（55 个 REST 接口）</div>
  <div class="layer">
    <div class="tag">接口层</div>
    <div class="body">
      <div class="row mono small">
        enigma ｜ teardown ｜ teaching ｜ analysis ｜ attack ｜ lab ｜ challenge ｜ configs ｜ survey
      </div>
      <div class="note">FastAPI：请求校验（Pydantic）、路由分发、后台线程会话管理</div>
    </div>
  </div>
  <div class="arrow">函数调用（无框架依赖）</div>
  <div class="layer">
    <div class="tag">核心层</div>
    <div class="body">
      <div class="row mono small">
        machine ｜ cryptanalysis ｜ bombe ｜ scoring ｜ teardown ｜ attack ｜ teaching ｜ survey
      </div>
      <div class="note">纯 Python 实现：转子坐标变换、步进逻辑、菜单推导、n-gram 评分、剪枝与会话调度</div>
    </div>
  </div>
  <div class="arrow">读写</div>
  <div class="layer">
    <div class="tag">数据层</div>
    <div class="body">
      <div class="row">
        <span class="chip mono">enigma.db（SQLite）</span>
        <span class="chip mono">ngram_model.json</span>
        <span class="chip mono">english_sample.txt</span>
      </div>
      <div class="note">配置、实验记录、挑战尝试、成就、问卷调查 ｜ 语言模型 ｜ 评测语料</div>
    </div>
  </div>
</div>
"""

ARCH_CSS = """
.stack { display: flex; flex-direction: column; gap: 0; }
.layer { display: flex; border: 1.2px solid #2b2b2b; border-radius: 6px; overflow: hidden; background: #fff; }
.layer .tag {
  flex: 0 0 74px; background: #eef1f4; border-right: 1.2px solid #2b2b2b;
  display: flex; align-items: center; justify-content: center;
  font-size: 13px; font-weight: 700; letter-spacing: 3px; writing-mode: vertical-rl;
}
.layer .body { flex: 1; padding: 12px 14px; }
.row { display: flex; flex-wrap: wrap; gap: 7px; margin-bottom: 7px; }
.chip {
  border: 1px solid #9aa7b1; border-radius: 4px; padding: 4px 10px; font-size: 12px;
  background: #fbfcfd;
}
.small { font-size: 12.5px; letter-spacing: 0; color: #1f2d38; }
.note { font-size: 10.5px; color: #6a737a; }
.arrow {
  text-align: center; font-size: 10.5px; color: #5a636a; padding: 7px 0;
  position: relative;
}
.arrow::before, .arrow::after {
  content: ""; position: absolute; left: 50%; width: 1px; height: 8px; background: #7b858c;
}
.arrow::before { top: -1px; }
.arrow::after { bottom: -1px; }
"""

MODULE_BODY = """
<div class="root">恩尼格玛虚拟实验平台</div>
<div class="wire"></div>
<div class="branches">
  <div class="mod">
    <div class="mh">拆开看</div>
    <div class="mb">
      <span>爆炸视图</span><span>转子三层解剖</span><span>反射器配线</span>
      <span>插线板拓扑</span><span>静态信号剖面</span>
    </div>
  </div>
  <div class="mod">
    <div class="mh">自己操作</div>
    <div class="mb">
      <span>键盘与灯板</span><span>滚轮／拖动拨转子</span><span>插线板拖拽连线</span>
      <span>配置保存</span><span>四转子演算</span>
    </div>
  </div>
  <div class="mod">
    <div class="mh">做实验</div>
    <div class="mb">
      <span>8 组递进实验</span><span>实验指导书</span><span>记录与对比</span>
      <span>报告导出</span>
    </div>
  </div>
  <div class="mod">
    <div class="mh">尝试破解</div>
    <div class="mb">
      <span>侦察（IC／频率）</span><span>已知词剪枝</span><span>位置搜索</span>
      <span>Bombe 菜单推导</span><span>三关挑战</span>
    </div>
  </div>
  <div class="mod">
    <div class="mh">教学评估</div>
    <div class="mb">
      <span>概念理解前后测</span><span>SUS 可用性量表</span><span>统计汇总</span>
      <span>报告导出</span>
    </div>
  </div>
</div>
"""

MODULE_CSS = """
.root {
  margin: 0 auto; width: 320px; text-align: center; padding: 9px 0;
  border: 1.4px solid #2b2b2b; border-radius: 5px; font-size: 13.5px; font-weight: 700;
  background: #eef1f4;
}
.branches { display: flex; gap: 12px; align-items: stretch; }
.wire { height: 16px; position: relative; }
.wire::before {
  content: ""; position: absolute; left: 12.5%; right: 12.5%; top: 50%;
  height: 1px; background: #7b858c;
}
.wire::after {
  content: ""; position: absolute; left: 50%; top: 0; height: 50%;
  width: 1px; background: #7b858c;
}
.mod { flex: 1; border: 1.2px solid #2b2b2b; border-radius: 6px; overflow: hidden; display: flex; flex-direction: column; }
.mh {
  background: #eef1f4; border-bottom: 1.2px solid #2b2b2b; text-align: center;
  font-size: 12.5px; font-weight: 700; padding: 7px 0; letter-spacing: 1px;
}
.mb { padding: 9px 10px; display: flex; flex-direction: column; gap: 6px; }
.mb span {
  font-size: 11px; color: #26313a; border-left: 3px solid #9aa7b1; padding: 3px 0 3px 7px;
  line-height: 1.35;
}
"""

FLOW_BODY = """
<div class="lane">
  <div class="node kb">键盘<span>按下 A</span></div>
  <div class="line"></div>
  <div class="node">插线板<span>A → A</span></div>
  <div class="line"></div>
  <div class="node">转子 III<span>A → B</span></div>
  <div class="line"></div>
  <div class="node">转子 II<span>B → J</span></div>
  <div class="line"></div>
  <div class="node">转子 I<span>J → Z</span></div>
  <div class="line"></div>
  <div class="node refl">反射器 B<span>Z → T</span></div>
</div>
<div class="turn">信号在反射器折返，沿原路逆映射返回</div>
<div class="lane back">
  <div class="node">转子 I<span>T → L</span></div>
  <div class="line"></div>
  <div class="node">转子 II<span>L → K</span></div>
  <div class="line"></div>
  <div class="node">转子 III<span>K → U</span></div>
  <div class="line"></div>
  <div class="node">插线板<span>U → U</span></div>
  <div class="line"></div>
  <div class="node lamp">灯板<span>U 亮</span></div>
</div>
"""

FLOW_CSS = """
.lane { display: flex; align-items: center; justify-content: space-between; }
.node {
  flex: 1; border: 1.2px solid #2b2b2b; border-radius: 5px; background: #fff;
  text-align: center; padding: 7px 2px; font-size: 11.5px; line-height: 1.5;
}
.node span { display: block; font-family: Consolas, monospace; font-size: 11px; color: #3d4a55; }
.node.kb { background: #f3f5f7; }
.node.refl { background: #f5efe9; }
.node.lamp { background: #f3f5f7; }
.line { flex: 0 0 20px; height: 1.4px; background: #2b2b2b; position: relative; }
.line::after {
  content: ""; position: absolute; right: -1px; top: -3.4px;
  border-left: 6px solid #2b2b2b; border-top: 4px solid transparent; border-bottom: 4px solid transparent;
}
.turn {
  text-align: center; font-size: 10px; color: #6a737a; margin: 9px 0 9px;
  border-top: 1px dashed #b9c2c9; border-bottom: 1px dashed #b9c2c9; padding: 5px 0;
}
.lane.back { flex-direction: row-reverse; }
.lane.back .line::after {
  right: auto; left: -1px;
  border-left: 0; border-right: 6px solid #2b2b2b;
}
.remark { flex: 0 0 86px; font-size: 9.5px; color: #6a737a; line-height: 1.5; padding-left: 8px; }
"""

ATTACK_BODY = """
<div class="steps">
  <div class="step">
    <div class="num">1</div>
    <div class="sh">侦察</div>
    <div class="sd">计算重合指数、字母频率与重复片段，判断密文是否被转子摊平</div>
    <div class="out">输出：IC ≈ 0.036，判定“接近随机”</div>
  </div>
  <div class="gap">→</div>
  <div class="step">
    <div class="num">2</div>
    <div class="sh">假设</div>
    <div class="sd">给出已知情报（转子、环、反射器），或猜测一段明文片段</div>
    <div class="out">输出：搜索空间压缩到 26³</div>
  </div>
  <div class="gap">→</div>
  <div class="step">
    <div class="num">3</div>
    <div class="sh">搜索</div>
    <div class="sd">遍历 17576 个起始位置，用 n-gram 模型给每个候选明文打分</div>
    <div class="out">输出：Top-k 候选与实时进度</div>
  </div>
  <div class="gap">→</div>
  <div class="step">
    <div class="num">4</div>
    <div class="sh">验证</div>
    <div class="sd">比较首选与次优得分差，回代明文，生成可复核的报告</div>
    <div class="out">输出：密钥、明文、可信度</div>
  </div>
</div>
"""

ATTACK_CSS = """
.steps { display: flex; align-items: stretch; }
.step {
  flex: 1; border: 1.2px solid #2b2b2b; border-radius: 6px; padding: 10px 11px 9px;
  display: flex; flex-direction: column; gap: 5px; background: #fff;
}
.num {
  width: 20px; height: 20px; border-radius: 50%; background: #2b2b2b; color: #fff;
  font-size: 11px; display: flex; align-items: center; justify-content: center;
}
.sh { font-size: 12.5px; font-weight: 700; letter-spacing: 2px; }
.sd { font-size: 10.5px; color: #3d4a55; line-height: 1.55; }
.out { font-size: 9.5px; color: #6a737a; border-top: 1px dashed #c3cbd1; padding-top: 5px; margin-top: auto; }
.gap {
  flex: 0 0 26px; display: flex; align-items: center; justify-content: center;
  font-size: 16px; color: #7b858c;
}
"""


USECASE_BODY = """
<div class="uc">
  <div class="actor">
    <div class="ico"></div>
    <div class="nm">学生</div>
  </div>
  <div class="sys">
    <div class="sysh">恩尼格玛虚拟实验平台</div>
    <div class="grid">
      <div class="case">拆解观察机器结构</div>
      <div class="case">手动操作密码机</div>
      <div class="case">运行教学实验并记录</div>
      <div class="case">四转子（M4）演算</div>
      <div class="case">发起分步破解</div>
      <div class="case">查看候选并验证</div>
      <div class="case">完成三关挑战</div>
      <div class="case">填写教学效果问卷</div>
    </div>
  </div>
  <div class="actor">
    <div class="ico"></div>
    <div class="nm">教师</div>
  </div>
</div>
<div class="lg">图示为学生的八个用例；教师除可执行演示类用例外，还可查看实验记录与调查统计</div>
"""

USECASE_CSS = """
.uc { display: flex; align-items: center; gap: 18px; }
.actor { flex: 0 0 78px; text-align: center; }
.actor .ico {
  width: 34px; height: 46px; margin: 0 auto 6px; position: relative;
}
.actor .ico::before {
  content: ""; position: absolute; left: 10px; top: 0; width: 14px; height: 14px;
  border: 1.6px solid #2b2b2b; border-radius: 50%; background: #fff;
}
.actor .ico::after {
  content: ""; position: absolute; left: 4px; top: 15px; width: 26px; height: 30px;
  border: 1.6px solid #2b2b2b; border-top: 0; border-radius: 0 0 13px 13px; background: #fff;
}
.actor .nm { font-size: 12px; font-weight: 700; }
.sys { flex: 1; border: 1.4px solid #2b2b2b; border-radius: 8px; padding: 12px 14px 14px; background: #fff; }
.sysh { text-align: center; font-size: 12.5px; font-weight: 700; margin-bottom: 10px; letter-spacing: 1px; }
.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 9px 14px; }
.case {
  border: 1px solid #9aa7b1; border-radius: 14px; padding: 7px 8px; text-align: center;
  font-size: 11px; background: #fbfcfd;
}
.lg { margin-top: 12px; text-align: center; font-size: 10px; color: #6a737a; }
"""

ER_BODY = """
<div class="er">
  <div class="chain">
    <div class="ent"><b>配置</b><span>saved_configs</span></div>
    <div class="rel"><i>1</i><div class="dia"><span>引用</span></div><i>N</i></div>
    <div class="ent"><b>实验记录</b><span>lab_records</span></div>
  </div>
  <div class="chain">
    <div class="ent"><b>挑战尝试</b><span>challenge_attempts</span></div>
    <div class="rel"><i>N</i><div class="dia"><span>达成</span></div><i>1</i></div>
    <div class="ent"><b>成就</b><span>achievements</span></div>
  </div>
  <div class="chain single">
    <div class="ent"><b>调查答卷</b><span>survey_responses</span></div>
    <div class="hint">单机采集，与其它实体无外键关联；统计项表 stats 为辅助表</div>
  </div>
</div>
"""

ER_CSS = """
.er { display: flex; flex-direction: column; gap: 16px; align-items: center; }
.chain { display: flex; align-items: center; gap: 8px; }
.ent {
  width: 190px; border: 1.4px solid #2b2b2b; border-radius: 4px; padding: 8px 6px;
  text-align: center; background: #eef1f4; position: relative;
}
.ent b { display: block; font-size: 12.5px; letter-spacing: 1px; }
.ent span { font-family: Consolas, monospace; font-size: 9.5px; color: #4b5860; }
.rel { display: flex; align-items: center; gap: 2px; }
.rel i { font-size: 10px; color: #5a636a; font-style: normal; }
.rel .dia {
  width: 76px; height: 76px; display: flex; align-items: center; justify-content: center;
  position: relative;
}
.rel .dia::before {
  content: ""; position: absolute; left: 12px; top: 12px; width: 50px; height: 50px;
  border: 1.2px solid #2b2b2b; background: #fff; transform: rotate(45deg);
}
.rel .dia span { position: relative; font-size: 10.5px; }
.hint { font-size: 10px; color: #6a737a; margin-left: 10px; width: 190px; text-align: left; }
.chain.single { align-items: center; }
"""

ENTITY_BODY = """
<div class="ents">
  <div class="ent2">
    <div class="eh">配置 saved_configs</div>
    <div class="attrs"><span>配置编号 id</span><span>配置名称 name</span><span>转子顺序 rotors</span><span>起始位置 positions</span><span>环设置 rings</span><span>反射器 reflector</span><span>插线板 plugboard</span><span>备注 note</span><span>创建时间 created_at</span></div>
  </div>
  <div class="ent2">
    <div class="eh">实验记录 lab_records</div>
    <div class="attrs"><span>记录编号 id</span><span>实验编号 exp_id</span><span>实验标题 exp_title</span><span>实验参数 params</span><span>实验结果 result</span><span>实验结论 conclusion</span><span>创建时间 created_at</span></div>
  </div>
  <div class="ent2">
    <div class="eh">挑战尝试 challenge_attempts</div>
    <div class="attrs"><span>尝试编号 id</span><span>挑战编号 challenge_id</span><span>是否成功 success</span><span>提交答案 answer</span><span>耗时 elapsed_ms</span><span>创建时间 created_at</span></div>
  </div>
  <div class="ent2">
    <div class="eh">成就 achievements</div>
    <div class="attrs"><span>成就编码 code</span><span>解锁时间 unlocked_at</span></div>
  </div>
  <div class="ent2">
    <div class="eh">调查答卷 survey_responses</div>
    <div class="attrs"><span>答卷编号 id</span><span>角色 role</span><span>前测作答 pre</span><span>后测作答 post</span><span>可用性作答 sus</span><span>总体评价 overall</span><span>文字建议 comment</span><span>创建时间 created_at</span></div>
  </div>
</div>
"""

ENTITY_CSS = """
.ents { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
.ent2 { border: 1.3px solid #2b2b2b; border-radius: 6px; overflow: hidden; background: #fff; }
.eh {
  background: #eef1f4; border-bottom: 1.2px solid #2b2b2b; text-align: center;
  font-size: 11.5px; font-weight: 700; padding: 7px 4px; letter-spacing: .5px;
}
.attrs { padding: 8px 8px 9px; display: flex; flex-wrap: wrap; gap: 5px; }
.attrs span {
  border: 1px solid #b3bcc4; border-radius: 9px; padding: 2px 7px; font-size: 9.5px;
  color: #26313a; background: #fbfcfd; white-space: nowrap;
}
"""

BOMBE_BODY = """
<div class="steps">
  <div class="step">
    <div class="num">1</div>
    <div class="sh">选词定位</div>
    <div class="sd">给出 12 字母已知词与偏移，先用自反性排除「明密同字母」的位置</div>
    <div class="out">输出：菜单边与偏移</div>
  </div>
  <div class="gap">→</div>
  <div class="step">
    <div class="num">2</div>
    <div class="sh">构造菜单</div>
    <div class="sd">把每个位置上的明文字母与密文字母连成一条边，合并成字母对应图</div>
    <div class="out">输出：连通分量（环路）</div>
  </div>
  <div class="gap">→</div>
  <div class="step">
    <div class="num">3</div>
    <div class="sh">遍历位置</div>
    <div class="sd">对 26³ 个起始位置逐一取出该窗口下的转子置换表</div>
    <div class="out">输入：核心置换 E<sub>i</sub></div>
  </div>
  <div class="gap">→</div>
  <div class="step">
    <div class="num">4</div>
    <div class="sh">假设传播</div>
    <div class="sd">假设 S(x)=y（26 种），沿菜单闭包传播插线约束，矛盾即回溯</div>
    <div class="out">输出：自洽的插线板</div>
  </div>
  <div class="gap">→</div>
  <div class="step">
    <div class="num">5</div>
    <div class="sh">回代排序</div>
    <div class="sd">用推得的插线板解密全文，核对已知词并用 n-gram 评分给候选排序</div>
    <div class="out">输出：候选密钥与明文</div>
  </div>
</div>
<div class="foot">判据是「结构是否自洽」而不是「像不像英语」，因此插线板未知也能收敛</div>
"""

BOMBE_CSS = """
.steps { display: flex; align-items: stretch; }
.step {
  flex: 1; border: 1.2px solid #2b2b2b; border-radius: 6px; padding: 10px 10px 9px;
  display: flex; flex-direction: column; gap: 5px; background: #fff;
}
.num {
  width: 20px; height: 20px; border-radius: 50%; background: #2b2b2b; color: #fff;
  font-size: 11px; display: flex; align-items: center; justify-content: center;
}
.sh { font-size: 12px; font-weight: 700; letter-spacing: 1.5px; }
.sd { font-size: 10px; color: #3d4a55; line-height: 1.55; }
.sd sub { font-size: 8px; }
.out { font-size: 9.5px; color: #6a737a; border-top: 1px dashed #c3cbd1; padding-top: 5px; margin-top: auto; }
.gap { flex: 0 0 20px; display: flex; align-items: center; justify-content: center; font-size: 15px; color: #7b858c; }
.foot { margin-top: 10px; text-align: center; font-size: 10px; color: #5a636a; }
"""


def render(name: str, body: str, css: str, width: int, height: int,
           scale: float = 2.4, zoom: float = 1.55) -> str:
    """按 zoom 放大排版后截图：画布宽度不变，字号相对画布变大，保证缩到 15cm 宽后仍可读。"""
    inner_w = int(round(width / zoom))
    pad = int(round(18 / zoom))
    long_h = int(round((height + 400) * zoom))
    html = f"""<!DOCTYPE html>
<html lang="zh"><head><meta charset="utf-8">
<style>{BASE_CSS.replace('__W__', str(width))}{css}
#zw {{ zoom: {zoom}; width: {inner_w}px; padding: {pad}px; background: #fff; }}
</style></head>
<body><div id="zw">{body}</div></body></html>"""
    tmp = os.path.join(tempfile.gettempdir(), f"{name}.html")
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(html)
    out = os.path.join(FIGS, f"{name}.png")
    subprocess.run(
        [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            f"--window-size={width},{long_h}",
            f"--force-device-scale-factor={scale}",
            "--virtual-time-budget=3000",
            f"--screenshot={out}",
            f"file:///{tmp.replace(os.sep, '/')}",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    trim(out, pad * scale * 1.0)
    return out


def trim(path: str, margin: int) -> None:
    """裁掉四周空白，只留内容加一圈边距。"""
    from PIL import Image, ImageChops

    im = Image.open(path).convert("RGB")
    bg = Image.new("RGB", im.size, (255, 255, 255))
    box = ImageChops.difference(im, bg).getbbox()
    if not box:
        return
    left = max(0, box[0] - int(margin))
    top = max(0, box[1] - int(margin))
    right = min(im.size[0], box[2] + int(margin))
    bottom = min(im.size[1], box[3] + int(margin))
    im.crop((left, top, right, bottom)).save(path)


def rotor_svg() -> str:
    """转子三层同轴示意图（纯 SVG，尺寸固定）。"""
    import math

    step = 360 / 26
    cx = cy = 290
    r_letter, r_notch, r_core, r_wire = 250, 208, 152, 96

    def polar(r: float, deg: float) -> tuple[float, float]:
        rad = math.radians(deg - 90)
        return cx + r * math.cos(rad), cy + r * math.sin(rad)

    out = [
        f'<circle cx="{cx}" cy="{cy}" r="{r_letter + 16}" fill="#fbfcfd" stroke="#2b2b2b" stroke-width="1"/>',
        f'<circle cx="{cx}" cy="{cy}" r="{r_notch}" fill="none" stroke="#c3cbd1" stroke-width="0.6" stroke-dasharray="2 4"/>',
        f'<circle cx="{cx}" cy="{cy}" r="{r_core}" fill="none" stroke="#c3cbd1" stroke-width="0.6" stroke-dasharray="2 4"/>',
    ]
    # 转子 I 的前八根接线：芯坐标下的固定映射，用直线表示
    for i, target in enumerate([4, 10, 12, 5, 11, 6, 3, 16]):
        x1, y1 = polar(r_core - 4, i * step)
        x2, y2 = polar(r_core - 4, target * step)
        out.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="#9aa7b1" stroke-width="0.8"/>'
        )
    for i in range(26):
        x, y = polar(r_core, i * step)
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.6" fill="#59656f"/>')
    nx, ny = polar(r_notch, 21 * step)
    out.append(f'<circle cx="{nx:.1f}" cy="{ny:.1f}" r="6.6" fill="#a4453d"/>')
    for i, ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
        x, y = polar(r_letter, i * step)
        color = "#a4453d" if ch == "V" else "#1a1a1a"
        weight = "700" if i == 0 else "400"
        out.append(
            f'<text x="{x:.1f}" y="{y + 5.2:.1f}" text-anchor="middle" font-size="14" '
            f'fill="{color}" font-weight="{weight}">{ch}</text>'
        )
    _, py = polar(r_letter + 15, 0)
    out.append(f'<path d="M {cx} {py + 3} L {cx - 9} {py - 11} L {cx + 9} {py - 11} Z" fill="#2f5d8a"/>')

    def mark(r: float, deg: float, text: str) -> str:
        x, y = polar(r, deg)
        return (
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="11" fill="#ffffff" stroke="#2f5d8a" stroke-width="1.2"/>'
            f'<text x="{x:.1f}" y="{y + 4.6:.1f}" text-anchor="middle" font-size="12.5" fill="#2f5d8a">{text}</text>'
        )

    out.append(mark(228, 34, "1"))
    out.append(mark(180, 205, "2"))
    out.append(mark(124, 118, "3"))
    return f'<svg viewBox="0 0 580 600" width="530" height="548">{"".join(out)}</svg>'


ROTOR_BODY = (
    """
<div class="split">
  <div class="art">__SVG__</div>
  <div class="txt">
    <div class="item"><i>1</i><b>字母环</b>窗口里看到的字母，可相对接线芯整体转动；环设置改变的就是这一层的角度。</div>
    <div class="item"><i>2</i><b>缺口环</b>缺口刻在字母环上（图中红点），因此只有窗口字母决定何时带动左侧转子。</div>
    <div class="item"><i>3</i><b>接线芯</b>26 个触点由 26 根导线固定连接，这才是真正的替换表，永不改变。</div>
  </div>
</div>
<div class="eqbox">
  <div class="eqline">
    <span class="eq">s = (p − r) mod 26</span>
    <span class="eq">芯触点 = (外壳触点 + s) mod 26</span>
  </div>
  <div class="cap">p：窗口字母　　r：环设置　　s：偏移量</div>
</div>
""".replace("__SVG__", "<SVG_PLACEHOLDER>")
)

ROTOR_CSS = """
.split { display: flex; gap: 16px; align-items: center; }
.art { flex: 0 0 540px; }
.txt { flex: 1; display: flex; flex-direction: column; gap: 10px; padding-right: 8px; }
.item { font-size: 12.5px; color: #26313a; line-height: 1.65; padding-left: 9px; border-left: 3px solid #9aa7b1; }
.item b { color: #14324d; margin-right: 4px; }
.item i {
  display: inline-flex; width: 16px; height: 16px; border-radius: 50%;
  border: 1px solid #2f5d8a; color: #2f5d8a; font-style: normal; font-size: 10px;
  align-items: center; justify-content: center; margin-right: 5px; vertical-align: 1px;
}
.eqbox { margin-top: 14px; border: 1px solid #c3cbd1; border-radius: 5px; padding: 11px 14px; background: #fbfcfd; text-align: center; }
.eqline { display: flex; gap: 40px; justify-content: center; margin-bottom: 7px; }
.eq { font-family: Consolas, monospace; font-size: 13.5px; color: #14324d; white-space: nowrap; }
.cap { font-size: 10.5px; color: #6a737a; letter-spacing: .3px; }
"""

STEP_BODY = """
<div class="steps">
  <div class="state">
    <div class="rotors"><span>左 A</span><span>中 D</span><span class="rk">右 V</span></div>
    <div class="flag">右转子正对缺口 V</div>
  </div>
  <div class="move"><span>按一次键</span><b>单步进</b></div>
  <div class="state">
    <div class="rotors"><span>左 A</span><span>中 E</span><span>右 W</span></div>
    <div class="flag">中转子被带动，落在缺口 E</div>
  </div>
  <div class="move"><span>再按一次</span><b>双步进</b></div>
  <div class="state">
    <div class="rotors"><span class="mv">左 B</span><span class="mv">中 F</span><span class="mv">右 X</span></div>
    <div class="flag">左右同时前进，中转子跳过一格</div>
  </div>
</div>
<div class="foot">红框表示该转子正对缺口，蓝框表示本步发生移动。序列 ADV → AEW → BFX：中转子走到缺口 E 后，下一次按键左右转子同时前进，故三转子的本质状态总数为 26×25×26 = 16900，而非 26³。</div>
"""

STEP_CSS = """
.steps { display: flex; align-items: center; justify-content: space-between; }
.state { flex: 1; border: 1.2px solid #2b2b2b; border-radius: 6px; padding: 10px 10px 8px; }
.rotors { display: flex; gap: 6px; margin-bottom: 8px; }
.rotors span {
  flex: 1; text-align: center; font-family: Consolas, monospace; font-size: 13px;
  border: 1px solid #9aa7b1; border-radius: 4px; padding: 6px 0; background: #fbfcfd;
}
.rotors .rk { border-color: #a4453d; color: #8a2f28; background: #fdf6f4; }
.rotors .mv { border-color: #2f5d8a; color: #14324d; background: #f2f6fa; }
.flag { font-size: 10px; color: #5a636a; line-height: 1.5; }
.move { flex: 0 0 108px; text-align: center; }
.move span { display: block; font-size: 9.5px; color: #6a737a; margin-bottom: 3px; }
.move b { font-size: 11px; color: #8a2f28; }
.move::after {
  content: "→"; display: block; font-size: 15px; color: #7b858c; margin-top: 2px;
}
.foot { margin-top: 12px; font-size: 10px; color: #5a636a; text-align: center; }
"""


def main() -> None:
    os.makedirs(FIGS, exist_ok=True)
    rotor_body = ROTOR_BODY.replace("<SVG_PLACEHOLDER>", rotor_svg())
    jobs = [
        ("fig3-1-usecase", USECASE_BODY, USECASE_CSS, 1080, 360),
        ("fig4-1-arch", ARCH_BODY, ARCH_CSS, 1080, 462),
        ("fig4-2-modules", MODULE_BODY, MODULE_CSS, 1080, 372),
        ("fig4-3-flow", FLOW_BODY, FLOW_CSS, 1080, 288),
        ("fig4-4-attack", ATTACK_BODY, ATTACK_CSS, 1080, 264),
        ("fig4-5-er", ER_BODY, ER_CSS, 1080, 300),
        ("fig4-6-entity", ENTITY_BODY, ENTITY_CSS, 1080, 420),
        ("fig4-7-rotor", rotor_body, ROTOR_CSS, 1180, 640),
        ("fig4-8-stepping", STEP_BODY, STEP_CSS, 1080, 212),
        ("fig4-9-bombe", BOMBE_BODY, BOMBE_CSS, 1080, 264),
    ]
    for name, body, css, width, height in jobs:
        path = render(name, body, css, width, height)
        print("已生成", path)


if __name__ == "__main__":
    main()
