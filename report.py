"""Build the standalone Chinese results report. Run from the release root."""
from pathlib import Path
import base64,json,sys

def embed(p):return 'data:video/mp4;base64,'+base64.b64encode(Path(p).read_bytes()).decode('ascii')
def metrics(phase,version,group):
    return json.loads((Path('runs/confirmation')/(phase+'-metrics.json')).read_text())[version][group]
def rows(items):
    out=''
    for label,phase,version,group in items:
        m=metrics(phase,version,group)
        out+=f"""<tr><td>{label}</td><td>{m['matched']}/{m['true']}</td><td>{m['fp']}</td><td>{m['fn']}</td>
        <td>{m['within2']}</td><td>{m['usable']}</td><td><b>{m['f1']:.2%}</b></td></tr>"""
    return '<div class="scroll"><table><thead><tr><th>条件</th><th>命中 / 真值</th><th>误报</th><th>漏检</th><th>±2 帧</th><th>可用片段</th><th>事件 F1</th></tr></thead><tbody>'+out+'</tbody></table></div>'
def main(video,target):
    confirm=rows([(label,'confirm',model,'confirm/'+kind) for label,model,kind in [
    ('C · 固定机位','C','base'),('C · 模拟手抖','C','drift'),('C · 固定机位静音','C-muted','base'),
    ('B · 固定机位','B','base'),('B · 模拟手抖','B','drift'),('B · 固定机位静音','B-muted','base')]])
    reg=rows([(label,phase,'C',group) for label,phase,group in [
    ('GolfDB · 合计','test','golf/all'),('真人 · 正面','test','golf/face'),('真人 · 侧后方','test','golf/line'),
    ('真人 · 其他','test','golf/other'),('模拟 · 360p','test','legacy/base'),('模拟 · 360p 手抖','test','legacy/drift'),
    ('模拟 · 1080p','test','hd/base'),('模拟 · 1080p 手抖','test','hd/drift'),('广角 · 1080p','wide','wide/base'),
    ('广角 · 1080p 手抖','wide','wide/drift')]])
    page="""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>RangeLab | 挥杆检测实测</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f5ef;color:#153332;font-family:Inter,-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;line-height:1.7}
header{background:#0b2728;color:#f2f6ef}header>div,main,footer{width:min(1050px,92%);margin:auto}header>div{padding:44px 0 36px}
nav{display:flex;justify-content:space-between;gap:16px;align-items:baseline;font-size:13px;font-weight:680;letter-spacing:.12em;color:#baf36c;border-bottom:1px solid #41605b;padding-bottom:20px}
h1,h2,h3,p{margin:0}h1{font-size:clamp(30px,4.1vw,54px);font-weight:720;line-height:1.23;letter-spacing:-.02em;margin:34px 0 16px}header p{max-width:800px;color:#ccdbd4;font-size:17px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(212px,1fr));margin-top:36px;gap:18px}.stats div{border-top:1px solid #426563;padding-top:13px}
.stats strong{display:block;color:#c3f177;font-size:36px;line-height:1.4;font-variant-numeric:tabular-nums}.stats span{font-size:14px;color:#d3e3dc}
section{padding:38px 0;border-bottom:1px solid #c6d3cb}h2{font-size:clamp(23px,3vw,30px);margin:0 0 12px;letter-spacing:-.02em}h3{font-size:19px;margin:22px 0 6px}
p{margin:8px 0;max-width:900px}em{font-style:normal;color:#16705e;font-size:13px;font-weight:750;letter-spacing:.12em}small{color:#48635b;font-size:14px;line-height:1.6}
.scroll{overflow:auto;background:white;border-radius:12px;border:1px solid #d8e0d6;margin:22px 0 14px}table{border-collapse:collapse;width:100%;min-width:680px;font-size:15px;font-variant-numeric:tabular-nums}
th,td{border-bottom:1px solid #e1e9e4;text-align:right;padding:12px 15px}th:first-child,td:first-child{text-align:left}th{font-size:13px;background:#deebe2;color:#27534a}tbody tr:hover{background:#f0f8e7}tr:last-child td{border:0}
button{font:inherit;padding:7px 14px;border:1px solid #a3b9ae;background:#fff;color:#20493e;border-radius:30px;cursor:pointer;margin:4px 4px 4px 0;font-size:14px}button:hover,button:focus-visible{background:#d4f5a2}
video{display:block;width:100%;aspect-ratio:16/9;background:#122b2a;border-radius:12px;margin:16px 0 9px}aside{margin:24px 0 0;background:#fff2df;border-left:4px solid #bd6c34;padding:16px 20px;border-radius:0 10px 10px 0}
code{font-family:ui-monospace,monospace;font-size:.92em;overflow-wrap:anywhere}a{color:#156b56}pre{padding:20px;background:#112e2f;color:#dbf7cd;border-radius:10px;white-space:pre-wrap}footer{padding:28px 0 44px;font-size:14px}
</style></head><body><header><div><nav><span>RANGELAB</span><span>HYBRID SWING DETECTION</span></nav>
<h1>哪一杆值得保留？</h1><p>把连续练习拆成独立击球片段。主角实击才计入，空挥、邻位击球和行人经过都属于干扰。这里分别检验事件识别、击球时间和片段完整性。</p>
<div class="stats"><div><strong>200 / 206</strong><span>GolfDB 真人命中 · 160 × 160</span></div><div><strong>191 / 206</strong><span>真人可用片段 · 92.72%</span></div><div><strong>72.73%</strong><span>独立 1080p 三组最低 F1</span></div><div><strong>0 / 1</strong><span>额外真人竖屏慢放 · 自动命中</span></div></div></div></header>
<main><section><em>01　FINAL HOLDOUT</em><h2>新广角场次中，遮挡仍是关键难点</h2>
<p>最终版 C 冻结后，用 4 段新种子 Blender 模拟视频做确认。每段 13 秒、1920 × 1080、30 fps。合计 6 次主角实击、6 次空挥、9 次邻位实击，包含 1 段主角零实击的练习。</p>
"""+confirm+"""
<small>三组使用相同的四段视频，只有六次独立实击。±2 帧表示命中误差不超过约 67 毫秒的数量。静音与原声分别重新提取离位提议。另测静音加抖动，B 与 C 的 F1 分别为 50.00% 和 80.00%，此项未加入预设三组。</small>
<aside><b>最差组没有提升。</b> C 的静音 F1 比 B 高 10.61 个百分点，但原声、手抖两组保持不变。手抖时，3 杆无遮挡全部命中，3 杆有遮挡只命中 1 杆。主角零击球场次未误报。样本很小，无法据此估算真实练习场的误报率。</aside>
<h3>失败回放 · 被遮挡的一杆</h3><p>判断窗口为 ±15 帧。主角在第 89 帧击球，程序报在第 107 帧，晚了 18 帧。严格评分同时产生一个漏检和一个误报。下方为未叠加评分标记的模拟原片。</p>
<video controls playsinline preload="metadata" id="miss" src='"""+embed('confirm/media/bay14841622.mp4')+"""'></video>
<button data-v="miss" data-t="2.966667">真值 · 2.97 秒</button><button data-v="miss" data-t="3.566667">预测 · 3.57 秒</button><button data-v="miss" data-t="7.133333">下一杆 · 7.13 秒</button><small>点选时刻可暂停定位。</small></section>
<section><em>02　REAL FOOTAGE</em><h2>真人单杆测试与 1080p 手机测试要分开看</h2>
<p>在 206 段标准速度 GolfDB 旧测试视频中，V1 全画面运动基线命中 201 杆、误报 7 次，F1 为 97.10%。C 版少命中 1 杆，误报降到 1 次，F1 为 98.28%。两版均有 191 段符合完整切片标准。C 版 198 次击球时刻落在 ±2 帧内。</p>
<p>额外检验一段来自 GolfPosePro 的真实 HEVC 手机视频。时长 24.97 秒，编码尺寸 1920 × 1080，按旋转标记呈现 1080 × 1920。逐帧检查可见球在第 452 与 453 帧之间离开。默认速度和指定四倍慢放都没有触发自动切片。</p>
<aside><b>可复核候选和自动结果分开存放。</b> 针对这一已看过的失败样本，复核工具加入深色球检测后，在 10 个候选中把第 453 帧排在第一。前 3 个中另两个时间点不匹配。这是单例调试，未做独立真人高清验证。</aside></section>
<section><em>03　REGRESSION</em><h2>回归集上的改进能否重现？</h2>
<p>前三批旧测试数据参与过版本诊断，以下用于回归对照。七组中最低 F1 出现在 GolfDB 其他视角，30/33，F1 为 95.24%。下表里的合计和子组相互重叠。</p>
"""+reg+"""
<h3>成功回放 · 同一场次的三版结果</h3>
<p>初版 A 把另一处亮点当作目标，漏掉全部三杆。B 对多个候选位置比较离位证据后找到两杆。C 检查击球前后的相对亮区变化，找回行人遮挡的一杆。第 3 杆击球时间仍偏晚 5 帧。</p>
<video id="ok" controls playsinline preload="metadata" src='"""+embed(video)+"""'></video>
<button data-v="ok" data-t="2.46667">空挥 · 2.47 秒</button><button data-v="ok" data-t="6.4">遮挡 · 6.40 秒</button><button data-v="ok" data-t="10.83333">第 2 杆 · 10.83 秒</button><button data-v="ok" data-t="15.1">第 3 杆 · 15.10 秒</button></section>
<section><em>04　METHOD</em><h2>代码如何迭代</h2><p>AI 编写视觉特征、候选程序生成器和修复代码。本地搜索器根据误报与漏检生成、编译并测量 Python 决策规则。三轮共 523 + 452 + 37 = 1,012 次评测。跨轮存在重复规则。搜索复用从视频解码出的特征，最终版另跑原始 MP4 导出。</p>
<p>开发集以七组最低事件 F1 为第一排序指标。简单合并的最低分为 73.17%，强制两路同时触发降到 14.08%，首轮搜索达到 96.86%，加入视觉复现性与邻近动作区分后达到 97.92%。B、C 的后续改动各有新的确认集和独立锁定文件。</p>
<p>30 fps 下，预测时刻与真值按 ±15 帧做一对一匹配。事件 F1 等于两倍命中数除以真值数与预测数之和。片段默认前取 63 帧、后取 48 帧，包含击球帧，边界处截断。可用片段还须完全覆盖准备到收杆，只含一次主角实击，额外画面不超过 90 帧。</p>
<h3>处理你自己的视频</h3><pre>python3 -m pip install -r requirements.txt
python3 process.py practice.mp4 --out my-session
python3 reproduce.py --out work/my-run</pre>
<p>需要 FFmpeg 与 ffprobe。正常速度的 60 fps 不用指定慢放。自动片段在 <code>automatic</code> 目录。若没有自动结果，<code>review</code> 会单独列出最多三个候选。算法离线运行，建议固定机位、完整入镜并保留原声。</p>
</section></main><footer>数据来源　<a href="https://github.com/wmcnally/golfdb">GolfDB</a>　·　<a href="https://github.com/ryanboscobanze/GolfPosePro">GolfPosePro</a>　·　RangeLab 自建三维场景与合成音效。真人原片未随包分发。<br>2026-12-30　/　RangeLab　/　研究复现版</footer>
<script>for(const b of document.querySelectorAll('button[data-v]')){b.onclick=()=>{const v=document.getElementById(b.dataset.v);v.pause();v.currentTime=Number(b.dataset.t);};}</script>
</body></html>"""
    Path(target).write_text(page,encoding='utf-8')
if __name__=='__main__':main(sys.argv[1],sys.argv[2])
