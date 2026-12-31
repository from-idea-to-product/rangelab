# RangeLab · Hybrid Swing Detection

这是一个离线练习视频切片工具、Blender 仿真器和可复现实验。当前发布版本是 C。它适合先筛选再回看。未验证手机实时运行、全场次无人看护或真实连续练习的准确率。

## 直接处理你的视频

本次使用 Python 3.12、FFmpeg / ffprobe 7.1.6、Blender 4.3.2 和 Linux CPU。仅做识别时无需 Blender、模型 API、点选球位或下载 GolfDB。FFmpeg 需要支持 libx264 和 AAC。请从解压目录运行命令，使用新输出目录。

    python3.12 -m venv .venv
    . .venv/bin/activate
    python3 -m pip install -r requirements.txt
    python3 process.py hd/media/bay8291130.mp4 --out demo
    python3 process.py /path/to/practice.mp4 --out my-session

- summary.json 记录自动片段和待复核片段的数量。automatic/cuts.json 提供秒数、零基帧号、击球前后的范围和判定证据。automatic/swing-001.mp4 等为导出结果。
- 若无自动命中，process.py 在 review 目录另存最多三个候选和 review.json。它们可能是练习动作、阴影或其他人。候选不计入自动分数。--no-review 可关闭，--no-export 仅写 JSON。--mute 在识别时忽略声音，导出时仍保留原音。
- 正常速度拍摄的 1080p30 或 1080p60 使用默认设置。若文件已按四倍慢动作播放，可加 --slow-factor 4。此选项会按比例换算时间、加长片段，并关闭主检测器的声音分支。复核工具只用它控制导出长度。
- rangelab.py 是单独的 C 版自动检测入口，显式加 --export 才会写 MP4。对于帧率信息异常的视频可加 --normalize。detect.py 是旧 B 版对照。review.py 可独立执行。
- 建议使用固定机位，球位和整个人入镜，保留击球原声。尽量避免过广的视角。系统假定练习时球位相对固定。场地切镜、大幅摇摄、严重逆光、竖屏慢放都可能导致漏检。视频会读取两遍，长片需要足够内存和临时磁盘。超过几十分钟的录制尚未实测。
- 处理全画面运动和配准时使用缩略图及运动网格。球位邻域直接从原始解码像素取样，1080p 录制取 96 × 96 细节区域。非 30 fps 或带旋转信息的录制先经 FFmpeg 纠正方向并归一化时间。导出重新从原片按时间截取，保留画面尺寸和原始播放帧率，重新编码为 H.264。

## 实测结论

开发与旧测试曾参与迭代。只有 confirm 目录下的四场是本轮 C 版最终独立模拟确认集。每场 13 秒，六次主角实击、六次空挥、九次邻位实击，包含一次纯空挥场次。三种输入变换共享相同六次实击。

| 独立模拟组 | B 版 F1 | C 版 F1 | C 命中 | 误报 | 漏检 | ±2 帧 | 可用切片 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1080p 原片 | 76.92% | 76.92% | 5/6 | 2 | 1 | 4 | 5 |
| 1080p 模拟手抖 | 72.73% | 72.73% | 4/6 | 1 | 2 | 4 | 4 |
| 1080p 静音 | 72.73% | 83.33% | 5/6 | 1 | 1 | 3 | 5 |

C 在独立静音条件有收益。预先规定的三组最低 F1 仍是 72.73%。额外的静音加手抖组从 50% 到 80%，没有纳入上述三组。手抖条件下无遮挡为 3/3，有遮挡为 1/3。固定机位第 89 帧上的一杆报到了 107 帧，超过容差，记一次漏检和一次误报。第 141 帧还有一次误报。所有条件下纯空挥场次均未触发。样本量太小，不能推断总体准确率。

| 回归集 | 样本 | V1 命中 / 误报 | 初版 A 命中 / 误报 | B 命中 / 误报 | C 命中 / 误报 |
| --- | ---: | ---: | ---: | ---: | ---: |
| GolfDB 真人 160 × 160 | 206 杆 | 201 / 7 | 200 / 1 | 200 / 1 | 200 / 1 |
| Blender 360p 原片 | 29 杆 | 13 / 9 | 29 / 3 | 29 / 0 | 29 / 0 |
| Blender 1080p 原片 | 15 杆 | 3 / 6 | 12 / 0 | 14 / 0 | 15 / 0 |
| 第二批广角 1080p 原片 | 6 杆 | 未测 | 3 / 0 | 3 / 0 | 6 / 0 |

GolfDB 真人回归 F1 从 97.10% 到 98.28%，代价是少命中一杆。200 次命中里 198 次在 ±2 帧以内，191 个完整可用切片，与 V1 的可用片段数量相同。它们是单杆裁剪视频。无法据此估计真人长视频每小时误报数。原始七组最低 F1 从直接合并候选的 72.73% 到初版 A 的 88.89%，再到 B 和 C 的 95.24%。七组为真人三个视角、360p 和 1080p 各自的原片与手抖版本。

额外使用一段公开的真人 1080p 手机慢放视频。编码 1920 × 1080，旋转后 1080 × 1920，749 帧。手工检查球在第 452 至 453 帧间离开。自动版默认速度和指定四倍慢放都漏检。复核工具在看到此例后改为检测亮球和暗球，第 453 帧在十个候选中排第一。其余九个不算命中。这个单例用于调试，不能当作盲测成绩。出处、文件哈希与两种速度预测在 checks 下。没有打包真人原片或其片段。

## 离线重放与继续搜索

    python3 verify.py
    python3 reproduce.py --out work/reproduction

verify.py 检查文件完整性、真值、评分器、分组和片段。reproduce.py 重跑三轮代码搜索、复核生成的每条日志和策略，再重放各版本的原始分数。加 --search-only 只读开发集。加 --skip-search 只重放评测。已提供 fixtures，其中是从原片提取的测量值与最少评分字段，GolfDB 人员和来源连通分组只保存摘要。运行本地搜索不需要重新解码视频。

    python3 learn.py --root fixtures --out work/new-search --rounds 12
    python3 rangelab.py hd/media/bay8291130.mp4 --policy work/new-search/strategy.json --out work/new-cuts --export

每一代在本地写出独立 Python 策略。程序根据误报添加或提高门槛，根据漏检增加恢复分支，尝试删除条件、重排优先级，并比较七组最低事件 F1、最低可用 F1、纯空场误报、各组均值与代码规模。最后完整重算胜出策略。learn.py 更新决策层，主程序中另有候选球位重排、稳定球位否决与相对变化补充。候选仅获得局部观测特征，程序语法限制可用字段和数值。搜索器使用缓存和规则合成，不依赖在线模型，也不允许程序直接编辑评分器。代码约束与哈希只能辅助复核，不能充当安全隔离环境。

- AI 在这次任务中修改检测与搜索代码。三轮本地搜索分别执行 523、452、37 次程序评测，跨轮有重复。前两轮源代码快照在 runs/exploration/snapshot 和 runs/visual/snapshot。每轮保留 programs、experiments.jsonl、rounds.json、policy.patch 和胜出程序。每行 groups 数组按真值数、命中、误报、可用数、±2 帧数、事件 F1 排列。
- 开发集简单并集最低 F1 为 73.17%，强制两路同时支持为 14.08%。首轮达到 96.86%，但静音模拟视频大量漏检。增加局部峰值区分度与相似球位重复变化后达到 97.92%。第二轮仍偏向声音。第三轮重引入重复性判据，保留相同七组开发成绩，静音开发组最低 F1 为 96.55%。
- A 在 runs/benchmark，B 在 runs/followup，C 在 runs/confirmation。分数文件是 *-scores.csv，逐杆结果是 *-events.csv，压缩 JSON 包括每场输出和信号。各次冻结的数据和代码摘要分开保存。后续调整只把已经看过的场次当回归集。原先的测试结果均保留。
- B 用同一传感器比较最多三个球位，以多个可信离位事件决定切换。若动作前后仍有稳定物体，会否决仅靠全画面运动触发的候选。C 补充了击球前后亮区面积相对变化和晚期稳定性。早期补充规则大量误判球杆归位，见 checks/occupancy-*.log 与对应的 Python 快照。C 在旧 360p 静音开发原片和手抖版分别仍有 2 次与 1 次误报。
- 识别评分由 lab/score.py 和 bench.py 实现。零基帧号，30 fps，以 ±15 帧做一对一分配。F1 为 2TP/(2TP+FP+FN)。有效切片必须覆盖 Address 至 Finish，仅含一次主角击球，额外画面至多 90 帧。默认取击球前 63 帧与后 48 帧，含击球帧共 112 帧。评估 CSV 的 end 包含尾帧，命令行 JSON 的 end_exclusive 排除尾帧。误报标签可能重叠。

## 从视频重新提取

以下仅当需要重新解码真人原片时使用。获取原片需要遵守数据提供方的许可。已有缓存可跳过下载和抽取。使用空的 work/raw，修改底层检测器时请新建缓存目录。

    (cd v1 && python3 fetch.py && python3 extract.py && python3 rebuild.py)
    for part in dev test; do
      python3 prepare_real.py v1/data --split "$part" --out work/raw
      python3 prepare_sim.py --source legacy --split "$part" --out work/raw
      python3 prepare_sim.py --source hd --split "$part" --out work/raw
      python3 prepare_b.py --source v1/data --split "$part" --root work/raw
    done
    python3 prepare_b.py --wide --split test --root work/raw
    python3 confirmation.py decode --root work/raw
    python3 reproduce.py --data work/raw --out work/from-pixels

GolfDB 按球员和来源视频的连通分组分配，标准速度 306 段用于拟合旧版线性模型，246 段开发，206 段回归。后两组合计 452 段均从 MP4 解码并与旧运动网格逐帧比对。使用 [GolfDB 作者项目](https://github.com/wmcnally/golfdb) 的研究数据和 [GolfPosePro](https://github.com/ryanboscobanze/GolfPosePro) 额外样本。后者的相对路径与固定版本在 checks/phone-input.json。历史素材与权重用于研究复核，商业使用请先核对来源许可。

## Blender 工程和视频

    python3 generate.py --output work/new-hd --only bay9466113 --jobs 1 --threads 2
    python3 challenge_plan.py work/new-wide
    python3 generate.py --output work/new-wide --existing-plans --only bay86896701
    python3 confirm_plan.py work/new-confirm
    python3 generate.py --output work/new-confirm --existing-plans --only bay14841622
    blender -b hd/scene/bay9466113.blend -t 2 --python-exit-code 1 -P inspect_blend.py

去掉 --only 可重新渲染对应整批。提供了三个可打开的 .blend 场景，Blender 时间轴比视频帧号大 1。32 段 Blender 练习视频中，16 段为新渲染的 1080p，共 8,040 帧，另有 16 段沿用 360p，共 15,360 帧。人物与击球用近似运动学、几何碰撞判据、简化飞行和合成音效，不是实测人体动力学。truth 目录含事件及逐帧投影数据。音频包含邻位、擦地和独立噪声。标记只用于评分或事后回放。手抖为对同一原片增加有种子的位移和旋转。

examples/confirmation 保存最终独立集的实际输出，包含误报。examples/c-aim 是找回被遮挡一杆的回归例。examples/c-30 和 c-60 的来源都是 bay9466113，其中 60 fps 仅为同一视频复制帧并重编码的导出兼容性测试，首杆预测由第 184 帧变为第 191 帧。因此不能宣称输出帧率变化后时间误差不变。机器同时执行渲染，耗时仅供参考。每段 13 秒确认原片的 C 版检测约 6.8 至 7.3 秒，另需导出时间。

    python3 report.py examples/replay.mp4 work/results.html
    python3 checks/html_check.py work/results.html

报告包含离线可播放的两个视频。若需重制带标注的回放，用 replay.py 及可用的 Noto CJK 字体集合和 DejaVu Sans 字体，字体路径见脚本头部。跨平台编码与光流实现可能有细小差异，精确复核以附带原片和已锁定的特征为准。
