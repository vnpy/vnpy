# Windows安装指南

本文档中安装步骤适用的Windows系统包括：

- Windows 11
- Windows Server 2022

> 其他版本的Windows系统安装时可能遇到各种依赖库问题，不推荐使用。

在Windows系统上安装VeighNa，推荐使用官方推出的【VeighNa Studio Python发行版】，**尤其是初次接触Python的编程新手**。

作为一站式的量化投研交易Python环境，VeighNa Studio整合了：

- Python 3.13 64位（Python官网版本）
- VeighNa和其他相关依赖库
- VeighNa Station（VeighNa框架的图形化管理工具）

对于已经有比较丰富的编程经验或者需要用到特定Python发行版（如Anaconda）的用户，也可以采用手动安装的方案。


## VeighNa Studio方案

### 下载安装

在[VeighNa官网](https://www.vnpy.com/)可以下载VeighNa Studio安装包。

下载完成后，双击安装包进入VeighNa Studio 4.5.0安装程序（当前官网Windows安装包对应版本为4.5.0；推荐点击右键，选择【使用管理员身份运行】进行安装）。

首先进入欢迎页面【欢迎使用 VeighNa Studio 4.5.0 安装程序】，如下图所示：

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/install/44.png)

然后进入选择安装位置页面，如下图所示：

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/install/45.png)

> 推荐将VeighNa Studio安装在默认路径的C:\veighna_studio，其他VeighNa文档和教程中均使用该目录作为VeighNa安装目录进行讲解。

确认安装位置后进入安装进度页面。安装结束后进入【VeighNa Studio 4.5.0 安装程序结束】页面，如下图所示：

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/install/46.png)

此时桌面会出现VeighNa Station的图标，双击图标即可运行VeighNa Station。

### 使用

安装成功后，启动命令行工具即可直接使用VeighNa Studio Python发行版。

输入python即可进入python的交互式环境，如下图所示：

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/install/47.png)

此时在命令行中输入python代码就会立即执行。如果想运行pyqtgraph的自带的例子，可以依次输入以下代码：

```python3
from pyqtgraph import examples
examples.run()
```

此时则会弹出Examples的运行窗口，如下图所示：

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/install/30.png)

点击左侧的Basic Plotting则会弹出示例的图形界面，如下图所示：

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/install/31.png)

如果想打开jupyter lab进行投资研究工作，可以打开cmd，输入jupyter lab，即可成功启动，如下图所示：

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/install/32.png)

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/install/38.png)


## 手动安装方案

### 准备Python环境

首先请在电脑上准备好64位Python环境（最低版本为Python 3.13），推荐使用Python官网的发行版，也可以使用Anaconda、Miniconda、Canopy等发行版。

这里我们以Python官网的发行版为例，首先在[Python官网](https://www.python.org/downloads/windows/)下载安装文件，选择【Windows installer (64-bit)】，如下图所示：

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/install/48.png)

下载完毕后，双击文件进入Python安装向导，勾选【Add python.exe to PATH】选项后，点击【Install Now】进行安装，推荐使用默认设置一路点击【下一步】直到安装完成即可：

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/install/49.png)


### 下载安装VeighNa  

下载VeighNa源代码（Windows系统请选择zip格式）：

- [VeighNa Github下载地址](https://github.com/vnpy/vnpy/releases)
- [VeighNa Gitee下载地址](https://gitee.com/mirrors/vn-py/releases)

下载完成后解压，然后启动命令行工具（CMD或者PowerShell），进入源代码所在的目录后（即install.bat文件所在的目录），输入下列命令运行脚本执行一键安装：

```bat
.\install.bat
```

脚本默认从`https://pypi.vnpy.com`安装VeighNa及其依赖。TA-Lib只安装预编译的wheel包，无需单独安装底层C库。若提示找不到匹配的版本，请检查Python版本和镜像中的wheel包。也可以指定Python解释器和安装源。

```bat
.\install.bat python https://pypi.org/simple
```

如果某一步安装过程中发生错误，请截取保存命令行中的报错信息（**注意优先保存底部的报错内容**），前往VeighNa社区论坛发帖提问寻求帮助。

### 安装业务模块与启动VeighNa Trader

`install.bat`只安装VeighNa核心框架及桌面图形界面依赖（`vnpy[gui]`），不包含具体的交易接口、策略应用和数据库驱动。源代码目录中的示例脚本`examples/veighna_trader/run.py`默认导入了`vnpy_ctp`、`vnpy_ctastrategy`、`vnpy_ctabacktester`和`vnpy_datamanager`，运行前请先按需安装所需插件及默认数据库驱动：

```bash
python -m pip install vnpy_ctp vnpy_ctastrategy vnpy_ctabacktester vnpy_datamanager vnpy_sqlite
```

如果不需要其中的某些模块，也可以直接编辑`examples/veighna_trader/run.py`注释对应的导入与加载语句。

完成后，启动命令行工具，进入解压VeighNa源代码的目录下，在文件夹examples/veighna_trader中找到run.py文件，输入如下命令即可启动VeighNa Trader：

```bash
python run.py
```

请注意run.py中包含了较多的启动加载项（交易接口和应用模块），请根据自己所用的操作系统以及实际的交易需求修改调整使用（若需加载接口，取消接口前注释符号并先通过pip安装对应模块即可）。

连接接口介绍详见交易接口篇。

> 如果仅在无图形界面的服务器或脚本环境中运行，只需执行`python -m pip install vnpy`并按需安装插件模块。如果启动时出现一些库版本不兼容的情况，可根据提示对这些库重新pip安装。
