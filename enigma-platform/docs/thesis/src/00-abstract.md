# 摘　要

恩尼格玛密码机是转子密码机的代表，也是"算法公开、密钥保密"思想的早期实践。它的结构可拆、行为可观察、弱点可利用，但现有仿真软件多停留在"输入明文、输出密文"的黑箱阶段，学生看不到电流在转子中的走向。

本文设计并实现面向网络安全教学的恩尼格玛虚拟实验平台。平台采用前后端分离的四层架构：后端以纯 Python 实现转子坐标变换、缺口步进与双步进、n-gram 评分、已知明文剪枝、全空间搜索以及 Bombe 的菜单构造与插线板推导，提供 55 个 REST 接口；前端基于 Vue 3 与 Pinia 实现八个页面，提供爆炸视图、转子解剖、信号路径回放、八组实验、四步破解工作台与四转子演算。

平台围绕历史测试向量与数学性质构建了 63 项自动化测试。实验表明：20～200 字母密文的 Top-1 命中率为 92.5%～97.5%，Top-5 恒为 100%；全空间搜索耗时 0.27～2.09 秒；密文重合指数与随机字母不可区分；插线板达 6 对时朴素搜索完全失效，而 Bombe 在 12 字母已知词下排除 17566 个位置，首选即真密钥并推导出全部 6 对插线。

本文把机械语义转化为可验证的数据结构，使可视化成为引擎输出的投影，并把 Bombe 的破解思想分解为学生可独立完成的四个步骤。

**关键词**：恩尼格玛；密码学教学；可视化仿真；密码分析；Bombe

# Abstract

The Enigma machine is the representative rotor cipher machine and an early practice of the principle that "the algorithm is public while the key is secret". Its pedagogical value lies in three facts: the structure can be taken apart layer by layer, the behaviour can be observed step by step, and the weaknesses can be exploited one by one. Most existing simulators, however, remain black boxes mapping plaintext to ciphertext. Students see the result but not how the current travels through the rotors, nor how the plugboard defeats exhaustive search.

This thesis designs and implements an interactive Enigma virtual laboratory for cybersecurity education. The system adopts a four-layer architecture with separated front end and back end. The back end implements rotor coordinate transformation, notch stepping and double stepping, n-gram scoring, crib pruning, exhaustive key search, and a full Bombe with menu construction, loop propagation and plugboard deduction in pure Python, exposing 55 REST endpoints. The front end is built on Vue 3 and Pinia, providing eight pages and ten visualisation components: an exploded view, a three-layer coaxial rotor anatomy, a step-by-step signal path replay, eight guided experiments, a four-step cryptanalysis workbench, an M4 four-rotor page and a teaching-effect survey.

For correctness, 63 automated tests are built around historical test vectors and mathematical properties, covering single stepping, double stepping, ring settings, reciprocity, the absence of fixed points, consistency between the two engines and interface boundaries. Experiments show that the Top-1 success rate for ciphertexts of 20 to 200 letters ranges from 92.5% to 97.5%, while Top-5 remains 100%. A full search over 17,576 start positions takes 0.27 to 2.09 seconds. The measured index of coincidence of Enigma ciphertext (0.036–0.039) is indistinguishable from random letters. As the crib grows from 5 to 20 letters, the proportion of eliminated offsets rises from 16.1% to 61.0%. With six or more plugboard pairs in use, the success rate of naive position search drops to zero, whereas the full Bombe scans 17,576 positions with a 12-letter crib, rejects 17,566 of them, and returns the true key as its first candidate together with all six plugboard pairs.

The contributions are threefold: mechanical semantics are turned into verifiable data structures so that visualisation becomes a projection of engine output; a common implementation error, the notch drifting with the ring setting, is identified, corrected and covered by regression tests; and the idea behind the Bombe is reduced to four steps that students can carry out on their own.

**Key words**: Enigma; cryptography education; visual simulation; cryptanalysis; Bombe
