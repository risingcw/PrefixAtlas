<p align="center"><img src="../assets/brand/prefixatlas.png" width="105" alt="PrefixAtlas"></p>
<h1 align="center">PrefixAtlas</h1>
<p align="center"><a href="../README.md">English</a> · <a href="../web/README.md">离线实验室</a> · <a href="../RUNBOOK.md">GPU 运行指南</a> · <a href="../METHODS.md">实验设计</a></p>

**同样的预算，怎样让更多读者同时向 AI 提问？** PrefixAtlas 研究大模型推理时，重复阅读相同材料能节省多少提示词缓存，以及这会不会改变 RTX 4090 和 5090 的租用选择。

## 先用浏览器试一遍

[下载项目压缩包](https://github.com/risingcw/PrefixAtlas/archive/refs/heads/main.zip)，完整解压后双击 `web/index.html`。可以离线操作，无需显卡或云账号。

![缓存实验室](../assets/cache-lab.png)

1. 在 **Cache lab** 保持 16 名读者、4 份资料、75% 共享内容和 2,048 个缓存块。模拟命中率为 56.25%。
2. 把资料数量改成 8，串行模拟的命中率降到 0%。因为前一份资料会在下一位读者用到之前被淘汰。
3. 把容量增加到 4,096 个块，命中率回到 37.5%。
4. 切换到 **GPU pricing**，输入两张卡的实际小时价格、每秒输出 token 数和首字延迟。调整延迟上限，工具会标出满足要求且成本更低的卡，也可能两张都不合格。

示例使用合成请求。显存估算只包括提示词的 FP16 键值缓存。模型权重、解码、排队和调度都会影响实际结果。价格页默认数据仅用于演示，真实 GPU 性能尚待验证。

## 在本地复现

从仓库根目录运行以下命令。前三条只需要 Python 3.11 或 3.12。

```bash
python3 reuse.py --check
python3 prefixatlas.py plan
python3 analysis/summarize.py examples/synthetic-cross.csv
make audit
make check-go
make check-web
```

`make audit` 需要 C11、C++17 和 Make。Go 模拟器需要 Go 1.21 及以上，浏览器模型测试需要 Node.js 20 及以上。准备好 CUDA 工具链后可以运行 `make cuda`，在有兼容驱动和显卡的环境中运行 `make check-cuda`。

## 如何读懂结果

| 数据 | 能回答的问题 |
| --- | --- |
| [课堂缓存快照](../data/classroom.csv) | 所有相同前缀都能共用时，需要保存多少个不同的块？ |
| [Go 淘汰模拟](../data/cachetrace.csv) | 容量有限且请求依次到来时，多少缓存块能留到下一次访问？ |
| [GPU 实验](../RUNBOOK.md) | 在真实硬件上，吞吐、延迟和每百万输出 token 成本是多少？ |
| [SQL 汇总](../analysis/README.md) | 同一主机多次试验中，开启缓存后有多少次改变了显卡选择？ |

## 算力计划

主实验拟使用 Lium 的 RTX 4090 和 5090，先以 80 GPU 小时为上限进行试验，再根据实测耗时调整。完整方案含试验阶段，最高 1,600 GPU 小时，预算上限 880 美元。所有数字均为计划，未获批的额度不计入资助。AWS、Azure、Google Cloud 是可选复现环境。

欢迎提交[复现实验](../CONTRIBUTING.md)。请保留模型版本、输入摘要和匿名硬件参数，移除凭据、私人文本和服务器地址。
