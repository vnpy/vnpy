# Ubuntu安装指南

## 检查Python

VeighNa要求Python 3.13或更高版本。可运行`python3 --version`检查本地版本。


## 安装VeighNa

### 下载源代码

下载VeighNa源代码（Ubuntu系统请选择tar.gz格式）：

- [VeighNa Github下载地址](https://github.com/vnpy/vnpy/releases)
- [VeighNa Gitee下载地址](https://gitee.com/mirrors/vn-py/releases)

下载完成后，在压缩包所在目录打开终端，用tar命令解压，文件名换成实际下载的压缩包：

```bash
tar -xzf vnpy-版本号.tar.gz
```

### 执行一键安装

进入解压后的VeighNa源代码目录，运行安装脚本。脚本默认使用`python3`和`https://pypi.vnpy.com`，通过pip安装VeighNa及其依赖。

```bash
bash install.sh
```

TA-Lib只安装预编译的wheel包，无需编译底层C库。若镜像缺少匹配的wheel包，可以指定Python解释器和安装源。

```bash
bash install.sh python3.13 https://pypi.org/simple
```

> 若是在虚拟机上运行，请把内存调至4G以上，否则会报错内存不足。


## 安装业务模块与启动VeighNa Trader

`install.sh`只安装VeighNa核心框架及桌面图形界面依赖（`vnpy[gui]`），不包含具体的交易接口、策略应用和数据库驱动（如仅需无界面运行，可直接执行`python3 -m pip install vnpy`）。源代码目录中的示例脚本`examples/veighna_trader/run.py`默认导入了`vnpy_ctp`、`vnpy_ctastrategy`、`vnpy_ctabacktester`和`vnpy_datamanager`，运行前请先安装所需插件及默认数据库驱动（以下命令请使用与安装脚本相同的Python解释器；若前面指定了`python3.13`，请将后续命令中的`python3`替换为`python3.13`）：

```bash
python3 -m pip install vnpy_ctp vnpy_ctastrategy vnpy_ctabacktester vnpy_datamanager vnpy_sqlite
```

如果不需要其中的某些模块，也可以直接编辑`examples/veighna_trader/run.py`注释对应的导入与加载语句。

完成后，进入解压VeighNa源代码的目录下，在文件夹examples/veighna_trader中找到run.py文件，打开终端输入如下命令即可启动VeighNa Trader：

```bash
python3 run.py
```

请注意run.py中包含了较多的启动加载项（交易接口和应用模块），请根据自己所用的操作系统以及实际的交易需求修改调整使用（若需加载接口，取消接口前注释符号并先通过pip安装对应模块即可）。

请注意部分接口不支持Ubuntu系统，请不要加载。连接接口介绍详见交易接口篇（可查看接口支持的操作系统）。

> 如果启动时出现一些库版本不兼容的情况，可根据提示对这些库重新pip安装。


## 常见问题

### Python开发环境问题处理

如果安装时出现由于找不到头文件导致的报错“command ‘gcc’ failed with exit status 1”，可能是没有正确安装Python开发环境造成的。可以在终端中运行下述命令尝试解决：

```bash
sudo apt-get install 你的python软连接-dev
```

### 图形驱动问题处理

在有图形界面的Ubuntu系统上启动，如果出现qt.qpa.plugin: Could not load the Qt platform plugin "xcb" in "" even though it was found的报错，可以在终端中运行下述命令来安装libxcb-xinerama0，尝试解决图形驱动的依赖问题：

```bash
sudo apt-get install libxcb-xinerama0
```

### 中文编码问题处理

如果Ubuntu系统语言是英文，在连接CTP接口这类使用中文语言的接口时，可能会出现下述报错：

terminate called after throwing an instance of 'std::runtime_error'
what(): locale::facet::_S_create_c_locale name not valid

以普通用户运行安装脚本时不会修改系统语言设置。可以单独运行以下命令生成中文编码。

```bash
sudo locale-gen zh_CN.GB18030
```

如果还没有解决，可能是因为系统缺少中文字体支持。解决方法如下：

```bash
sudo apt-get update
sudo apt-get install -y fonts-noto-cjk fonts-wqy-zenhei fonts-wqy-microhei
fc-cache -f -v
fc-list :lang=zh | wc -l
sudo locale-gen zh_CN.UTF-8 zh_CN.GB18030
```

### 安装依赖与路径分隔符

如果还需要从源码安装C++交易接口，请先安装编译器。

```bash
sudo apt-get update
sudo apt-get install build-essential
```

如果使用`--no-build-isolation`参数，需要提前安装以下依赖库：

```bash
uv pip install meson-python meson pybind11
sudo apt-get update && sudo apt-get install -y ninja-build
```

此外，建议在Linux系统中使用正斜杠`/`作为路径分隔符，以避免路径解析问题。因此，推荐的安装命令如下：

```bash
uv pip install -e . --no-build-isolation --config-settings=build-dir=./{包的名字}/api
```

此命令将确保API文件夹被正确指定为构建目录，避免路径格式问题导致的安装失败。
