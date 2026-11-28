"""读 CSV 的统一入口。

为什么要包一层：八个命令各自 read_csv，空文件和「只有表头」两种最常见
的脏输入会一路走到画图，最后**静默产出一张空图** —— Up 0 / Down 0 /
NS 0，看着像画成功了。比报错更糟。

（实测：一个只有表头的 deg.csv 会安静地画出一张没有点的火山图。）
"""

import os
import pandas as pd


def read_table(path, **kwargs):
    """读 CSV；文件不存在 / 空文件 / 只有表头 / 解析失败，都变成一句人话。"""
    if not os.path.isfile(path):
        raise SystemExit(f'找不到文件：{path}')

    try:
        df = pd.read_csv(path, **kwargs)
    except pd.errors.EmptyDataError:
        raise SystemExit(f'{path} 是空文件（连表头都没有）')
    except pd.errors.ParserError as e:
        raise SystemExit(f'{path} 解析失败（分隔符或引号有问题）：{e}')

    if df.shape[0] == 0:
        raise SystemExit(f'{path} 里没有数据行（只有表头）')

    return df
