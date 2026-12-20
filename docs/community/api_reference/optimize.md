# 参数优化（`vnpy.trader.optimize`）

模块路径：`vnpy.trader.optimize`

---

## 类型别名

```python
OUTPUT_FUNC = Callable[[str], None]
EVALUATE_FUNC = Callable[[dict], dict]
KEY_FUNC = Callable[[tuple], float]
```

- `OUTPUT_FUNC`：进度与日志输出函数（默认`print`）。
- `EVALUATE_FUNC`：单组参数评估函数，接收参数字典并返回单次评估结果。
- `KEY_FUNC`：排序键函数，从单次评估结果中提取用于降序排列的目标数值。

---

## `OptimizationSetting`

```python
class OptimizationSetting:
    def __init__(self) -> None: ...
```

参数优化配置对象，记录待搜索的参数取值范围与优化目标名称。

### 属性

| 属性名 | 类型 | 初始值 | 说明 |
| --- | --- | --- | --- |
| `params` | `dict[str, list]` | `{}` | 参数名到候选取值列表的映射 |
| `target_name` | `str` | `""` | 优化目标统计指标字段名 |

### 方法

```python
def add_parameter(
    self,
    name: str,
    start: float,
    end: float | None = None,
    step: float | None = None,
) -> tuple[bool, str]
def set_target(self, target_name: str) -> None
def generate_settings(self) -> list[dict]
```

- `add_parameter`：不传`end`或`step`时添加固定值`[start]`，均传入时从`start`按`step`生成不超过`end`的候选值，只有恰好到达时才包含终点。起点和步长都是整数时保留整数类型，其余范围按十进制步长计算。返回`(是否成功, 提示信息)`。

---

## 多进程优化函数

```python
def check_optimization_setting(
    optimization_setting: OptimizationSetting,
    output: OUTPUT_FUNC = print,
) -> bool

def run_bf_optimization(
    evaluate_func: EVALUATE_FUNC,
    optimization_setting: OptimizationSetting,
    key_func: KEY_FUNC,
    max_workers: int | None = None,
    output: OUTPUT_FUNC = print,
) -> list[tuple]

def run_ga_optimization(
    evaluate_func: EVALUATE_FUNC,
    optimization_setting: OptimizationSetting,
    key_func: KEY_FUNC,
    max_workers: int | None = None,
    pop_size: int = 100,
    ngen: int = 30,
    mu: int | None = None,
    lambda_: int | None = None,
    cxpb: float = 0.95,
    mutpb: float | None = None,
    indpb: float = 1.0,
    output: OUTPUT_FUNC = print,
) -> list[tuple]
```

- `check_optimization_setting`：校验参数组合列表与`target_name`是否均非空，未通过时调用`output`提示并返回`False`。
- `run_bf_optimization`：多进程穷举评估全部参数组合，按`key_func`降序返回结果列表（`max_workers=None`时默认使用系统CPU核心数）。
- `run_ga_optimization`：多进程执行遗传算法参数寻优，按`key_func`降序返回结果列表。
