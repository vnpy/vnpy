# 数据服务


对于数据服务，VeighNa提供了标准化的接口BaseDatafeed（位于vnpy.trader.datafeed中），实现了更加灵活的数据服务支持。在全局配置中，和数据服务相关的字段都以datafeed作为前缀。

具体字段含义如下：
- datafeed.name：数据服务接口的名称，必须为全称的小写英文字母；
- datafeed.username：数据服务的用户名；
- datafeed.password：数据服务的密码。

以上字段对于大多数数据服务都是必填的，如果是token方式授权请填写在datafeed.password字段中。目前VeighNa Trader支持以下数据服务，**具体每个数据服务的细节可在对应的项目地址中找到**。

## 迅投研

迅投研是由睿智融科公司推出的专业数据服务，对于大部分个人投资者来说应该都是性价比比较高的选择：
- 项目地址：[vnpy_xt](https://github.com/vnpy/vnpy_xt)
- 数据分类：股票、期货、期权、基金、合约信息、财务信息
- 数据周期：日线、小时线、分钟线、TICK（实时更新）
- 注册申请：[迅投研](https://xuntou.net/#/signup?utm_source=vnpy)

## RQData

米筐RQData是由米筐科技公司推出的云端数据服务，提供了广泛的国内金融市场品种数据支持：
- 项目地址：[vnpy_rqdata](https://github.com/vnpy/vnpy_rqdata)
- 数据分类：股票、期货、期权、基金和黄金TD
- 数据周期：日线、小时线、分钟线、TICK（实时更新）
- 注册申请：[RICEQUANT](https://www.ricequant.com/welcome/purchase?utm_source=vnpy)

**请注意，配置信息里的username和password不是米筐官网登录用的账号和密码。**


## MultiCharts

MultiCharts是由艾杨软件推出的专业程序化交易软件，通过vnpy_mcdata接口可以直接读取MultiCharts客户端的数据服务：
- 项目地址：[vnpy_mcdata](https://github.com/vnpy/vnpy_mcdata)
- 数据分类：期货、期货期权、股票、ETF期权
- 数据周期：日线、小时线、分钟线、TICK（实时更新）
- 配置说明：`datafeed.name`填写`mcdata`，`datafeed.username`填写MultiCharts安装所在目录（如`C:/MCTrader14/APPs`）


## TuShare

TuShare是国内知名的开源Python金融数据接口项目，由大神Jimmy团队长期开发维护，除了行情数据外还提供许多另类数据：
- 项目地址：[vnpy_tushare](https://github.com/vnpy/vnpy_tushare)
- 数据分类：股票、期货、基金、指数
- 数据周期：日线、小时线、分钟线（盘后更新）
- 注册申请：[Tushare大数据社区](https://tushare.pro/)


## TQSDK
天勤TQSDK是由信易科技推出的Python程序化交易解决方案，支持期货及沪深股票历史K线查询（专业版可按起止时间下载，免费版限最近10000根K线）：
- 项目地址：[vnpy_tqsdk](https://github.com/vnpy/vnpy_tqsdk)
- 数据分类：期货、股票
- 数据周期：日线、小时线、分钟线（实时更新）
- 注册申请：[天勤量化-信易科技(shinnytech.com)](https://www.shinnytech.com/tianqin)


## Wind
万得Wind对于在国内金融机构工作的从业者来说，已经是工作中的标准配置，不管是股票、债券还是商品市场的数据，Wind可以说是应有尽有：
- 项目地址：[vnpy_wind](https://github.com/vnpy/vnpy_wind)
- 数据分类：股票、期货（其余品种视Wind终端权限与交易所映射而定）
- 数据周期：日线、小时线、分钟线
- 官方网站：[万得Wind](https://www.wind.com.cn/)

## iFinD
同花顺iFinD是同花顺公司推出的面向专业机构用户的金融数据终端，且在过去几年中的市场占有率快速上升：
- 项目地址：[vnpy_ifind](https://github.com/vnpy/vnpy_ifind)
- 数据分类：期货、期货期权、股票、ETF期权
- 数据周期：日线、小时线、分钟线（盘后更新）
- 注册申请：[iFinD金融数据终端](http://www.51ifind.com/)

## 掘金（GM）
掘金数据服务对接掘金量化终端，提供国内股票历史行情查询：
- 项目地址：[vnpy_gm](https://github.com/vnpy/vnpy_gm)
- 数据分类：股票
- 数据周期：日线、小时线、分钟线、TICK
- 配置说明：`datafeed.name`填写`gm`，`datafeed.password`填写掘金量化终端【系统设置】-【密钥管理】获取的token，使用时请保持掘金量化终端连接
- 官方网站：[掘金量化](https://www.myquant.cn/)

## Massive
Massive数据服务基于Massive REST API，提供美股市场历史K线数据查询：
- 项目地址：[vnpy_massive](https://github.com/vnpy/vnpy_massive)
- 数据分类：美股（股票、指数、期权）
- 数据周期：日线、小时线、分钟线
- 配置说明：`datafeed.name`填写`massive`，`datafeed.password`填写API Key
- 官方网站：[Massive](https://massive.com/)

## FTShare
FTShare数据服务支持国内期货及沪深京证券市场的历史K线数据查询：
- 项目地址：[vnpy_ftshare](https://github.com/vnpy/vnpy_ftshare)
- 数据分类：期货、股票、ETF、指数、可转债
- 数据周期：日线、分钟线
- 配置说明：`datafeed.name`填写`ftshare`，`datafeed.password`填写API Key

## Tinysoft
作为国内老牌金融数据公司的天软，其核心产品【天软.NET金融分析平台】（简称TinySoft），在券商研究所和自营领域积累了大量用户。翻看券商的金融工程研报时，经常会发现图表的备注信息中写有“以上数据来自天软”的数据来源说明：
- 项目地址：[vnpy_tinysoft](https://github.com/vnpy/vnpy_tinysoft)
- 数据分类：期货
- 数据周期：分钟线（实时更新）
- 注册申请：[天软.NET金融分析平台](http://www.tinysoft.com.cn/TSDN/HomePage.tsl)

## 脚本使用

调用数据服务接口查询K线和Tick历史数据，请参考[查询历史数据](../howto/datafeed.md)。


