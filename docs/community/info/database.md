# 数据库

VeighNa Trader目前支持以下七种数据库：

## SQL类数据库简介

### SQLite（默认）

SQLite是一个轻量的嵌入式数据库，无需安装和配置数据服务程序，是VeighNa的**默认数据库**。适合入门新手用户，其特点如下：
 - 存储在一个单一的跨平台的磁盘文件上；
 - 不需要在系统中配置、安装和管理；
 - 不需要一个单独的服务器进程。

#### SQLite配置字段

SQLite在VeighNa Trader中配置时，需填写以下字段信息：

| 字段名             | 值 | 是否必填 |
|---------           |---- | --- |
|database.name     | sqlite | 可选(不填默认使用sqlite)
|database.database   | 数据库文件（相对于trader目录） | 必填 |

SQLite配置示例如下所示：

| 字段名            | 值 |
|---------           |---- |
|database.name     | sqlite |
|database.database   | database.db |

### MySQL

MySQL是目前主流的开源关系型数据库，其特点如下：
 - 文档材料丰富，社区及用户活跃；
 - 支持多种操作系统，多种开发语言；
 - 可替换其他高性能NewSQL数据库兼容实现（如TiDB）。

#### MySQL配置字段

MySQL在VeighNa Trader中配置时，需要填写以下字段信息：

| 字段名            | 值 | 是否必填 |
|---------           |---- | ---- |
|database.name     | "mysql"| 必填 |
|database.host       | 地址 | 必填 |
|database.port       | 端口 | 必填 |
|database.database   | 数据库名 | 必填 |
|database.user       | 用户名 | 可选 |
|database.password   | 密码 | 可选 |

MySQL配置示例如下所示：

| 字段名            | 值 |
|---------           |----  |
|database.name     | mysql |
|database.host       | localhost |
|database.port       | 3306 |
|database.database   | vnpy |
|database.user       | root |
|database.password   |      |

### PostgreSQL

PostgreSQL是特性更为丰富的开源关系型数据库，只推荐熟手使用。相比于MySQL，其特点如下：
 - 采用多进程结构；
 - 支持通过扩展插件来新增功能。

#### PostgreSQL配置字段

PostgreSQL在VeighNa Trader中配置时，需要填写以下字段信息：

| 字段名            | 值 | 是否必填 |
|---------           |---- | ---- |
|database.name     | "postgresql" | 必填 |
|database.host       | 地址 | 必填 |
|database.port       | 端口 | 必填 |
|database.database   | 数据库名 | 必填 |
|database.user       | 用户名 | 必填 |
|database.password   | 密码 | 必填 |

PostgreSQL配置示例如下所示：

| 字段名            | 值 |
|---------           |----  |
|database.name     | postgresql |
|database.host       | localhost |
|database.port       | 5432 |
|database.database   | vnpy |
|database.user       | postgres |
|database.password   | 123456 |

请注意，VeighNa不会主动为关系型数据库创建数据库，所以请确保所填写的database.database字段对应的数据库已经创建好了。若未创建数据库，请手动连接数据库并运行该命令：
```sql
create database vnpy;  -- 将 vnpy 替换为配置中填写的 database.database
```


## 非SQL类数据库简介

### MongoDB

MongoDB是一个基于分布式文件储存（bson格式）的非关系型数据库，其特点如下：
 - 面向文档存储，操作比较简单；
 - 支持丰富的存储类型和数据操作；
 - 内置的热数据内存缓存实现更快的读写速度。

#### MongoDB配置字段

MongoDB在VeighNa Trader中配置时，需要填写以下字段信息：

| 字段名               |   值 |          是否必填|
|---------           |---- |  ---|
|database.name     | "mongodb" | 必填 |
|database.host       | 地址| 必填 |
|database.port       | 端口| 必填 |
|database.database   | 数据库名| 必填 |
|database.user       | 用户名| 可选 |
|database.password   | 密码| 可选 |
|database.authentication_source   | [创建用户所用的数据库][AuthSource]| 可选 |

MongoDB的带认证配置示例如下所示：

| 字段名             | 值 |
|---------           |----  |
|database.name     | mongodb |
|database.host       | localhost |
|database.port       | 27017 |
|database.database   | vnpy |
|database.user       | root |
|database.password   |      |
|database.authentication_source   | vnpy |

[AuthSource]: https://docs.mongodb.com/manual/core/security-users/#user-authentication-database

### QuestDB

QuestDB是一款开源高性能列式时序数据库，兼容PostgreSQL协议和SQL查询，擅长高吞吐写入与低延迟分析场景，其特点如下：
- 通过QuestDB ILP/HTTP高速写入K线和Tick数据；
- 通过PGWire执行建表、查询、汇总和逻辑删除；
- 使用QuestDB WAL表和`DEDUP UPSERT KEYS`支持重复数据覆盖。

请注意，QuestDB接口会同时使用两个服务端口：
- `database.port`：PGWire SQL端口（默认`8812`），用于建表、读取数据、查询汇总和逻辑删除；
- `database.http_port`：HTTP端口（默认`9000`），用于通过ILP/HTTP写入K线和Tick数据。

#### QuestDB配置字段

QuestDB在VeighNa Trader中配置时，需要填写以下字段信息：

| 字段名            | 值 | 是否必填 |
|---------          |---- | ---- |
|database.name      | "questdb" | 必填 |
|database.host      | 地址 | 必填 |
|database.port      | PGWire SQL端口 | 必填 |
|database.http_port | HTTP端口 | 必填 |
|database.database  | 数据库名 | 必填 |
|database.user      | 用户名 | 必填 |
|database.password  | 密码 | 必填 |

QuestDB配置示例如下所示：

| 字段名            | 值 |
|---------          |----  |
|database.name      | questdb |
|database.host      | localhost |
|database.port      | 8812 |
|database.http_port | 9000 |
|database.database  | qdb |
|database.user      | admin |
|database.password  | quest |

### DolphinDB

DolphinDB是一款高性能分布式时序数据库，适用于对读写速度要求较高的低延迟或实时分析场景（需要使用DolphinDB 3.0以上版本）。

#### DolphinDB配置字段

DolphinDB在VeighNa Trader中配置时，需要填写以下字段信息：

| 字段名            | 值 | 是否必填 |
|---------          |---- | ---- |
|database.name      | "dolphindb" | 必填 |
|database.host      | 地址 | 必填 |
|database.port      | 端口 | 必填 |
|database.database  | 数据库名 | 必填 |
|database.user      | 用户名 | 必填 |
|database.password  | 密码 | 必填 |

DolphinDB配置示例如下所示：

| 字段名            | 值 |
|---------          |----  |
|database.name      | dolphindb |
|database.host      | localhost |
|database.port      | 8848 |
|database.database  | vnpy |
|database.user      | admin |
|database.password  | 123456 |

### TDengine

TDengine是一款分布式、高性能、支持SQL的时序数据库，带有内建的缓存、流式计算、数据订阅等系统功能，能大幅减少研发和运维的复杂度（需要使用TDengine 3.3.4.8以上版本）。

#### TDengine配置字段

TDengine在VeighNa Trader中配置时，需要填写以下字段信息：

| 字段名            | 值 | 是否必填 |
|---------          |---- | ---- |
|database.name      | "taos" | 必填 |
|database.host      | 地址 | 必填 |
|database.port      | 端口 | 必填 |
|database.database  | 数据库名 | 必填 |
|database.user      | 用户名 | 必填 |
|database.password  | 密码 | 必填 |

TDengine配置示例如下所示：

| 字段名            | 值 |
|---------          |----  |
|database.name      | taos |
|database.host      | localhost |
|database.port      | 6030 |
|database.database  | vnpy |
|database.user      | root |
|database.password  | taosdata |


## 数据库配置（以MySQL为例）

本文档以MySQL为例，介绍数据库的配置过程。

首先在[MySQL官网](https://dev.mysql.com/downloads/)下载Windows版本安装包【MySQL Installer for Windows】，如下图所示：

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/database/1.png)

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/database/2.png)

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/database/3.png)

下载完成后得到msi格式的安装包，双击打开后选择【Full】模式安装MySQL，一路点击【Next】按钮即可完成安装。

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/database/4.png)

安装过程中将会自动从网站下载相关组件，先点击【Execute】按钮来补全，再点击【Next】按钮。

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/database/5.png)

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/database/6.png)

安装过程中将会要求输入3次密码，这里为了方便演示，我们将密码设置为1001，请在自己安装的过程中使用更加复杂安全的密码。  
安装完毕后会自动打开MySQL的图形管理工具MySQL WorkBench，点击菜单栏【Database】->【Connect to Database】，如下图所示：

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/database/7.png)

在弹出的对话框中，直接选择默认数据库Local Instance MySQL，然后点击【OK】按钮连接MySQL数据库服务器。

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/database/8.png)

在自动打开的数据库管理界面中，点击下图中菜单栏红色方框的按钮，来创建新的数据库。在【Name】中输入“vnpy”，然后点击下方的【Apply】按钮确认。

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/database/9.png)

在之后弹出的数据库脚本执行确认对话框中，同样点击【Apply】即可，这样就完成了在MySQL WorkBench的所有操作。

随后启动VeighNa Trader，点击菜单栏的【配置】，设置数据库相关字段：

- name要改成mysql（请注意大小写）；
- database改成vnpy；
- host为本地IP，即localhost或者127.0.0.1；
- port为MySQL的默认端口3306；
- user用户名为root
- password密码则是之前设置的1001。

```yaml
database.name: mysql
database.database: vnpy
database.host: localhost
database.port: 3306
database.user: root
database.password: 1001
```

填写完毕后如下图所示：

![](https://vnpy-doc.oss-cn-shanghai.aliyuncs.com/database/22.png)

保存完成配置修改后，重启VeighNa Trader来启用新的数据库配置。重启后，在打开VeighNa Trader的过程中若无报错提示，则说明MySQL数据库配置成功。 


## 脚本使用

调用数据库接口进行K线、Tick数据的读取、写入和删除操作，请参考[读写数据库](../howto/database.md)。


