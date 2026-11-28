# Modeling Workflow 0.1.13 海外基础源码候选

## 0.1.13 海外基础范围（2026-10-21）

新增显式 manifest 1.1 / `provider: "tripo-overseas"`，固定 `https://openapi.tripo3d.ai/v3`，仅开放 `submit`、`query`、`account_balance`、`download`。生成只接 H3.1 `v3.1-20260211` 的单图 front PNG 或 front/back 双 PNG；wire 固定 `geometry_quality: "standard"`、`texture: false`、`pbr: false`、`generate_parts: false`、`quad: false`、`smart_low_poly: false`，不接任意扩展参数。凭据须显式包装海外 provider/global scope；独立海外批准、账本及请求 SHA 域绑定区域、端点、模型与固定选项，中国站和 Q44 研究旧账均不可移用。

以下是最小只读余额 manifest，环境变量名仅作示例；完整公共请求仍需以当前 `modeling describe` 返回的 `implementation_sha256` 调用 `modeling.run`：

```json
{"schema_version":"1.1","provider":"tripo-overseas","operation":"account_balance","credential_ref":{"provider":"tripo-overseas","region":"global","reference":{"kind":"environment","name":"TRIPO_OVERSEAS_API_KEY"}}}
```

积分最多两位小数；无贴图单/双图当前公开基础价20 credits只作估价与本地最低预留，非云端硬扣费保证。终态缺 `credits_consumed` 时保留原预约，不推定零费用或释放额度。余额 GET 不授予收费权限。下载只接已有任务的新鲜完整 GLB，显式设置 `max_download_bytes`；不复用中国站 checkpoint，不含自动 retry、跨区 fallback、batch、resume、migration 或 bind。

本轮验证范围仅为受控模拟收费路径与一次真实余额 GET；未执行海外模型生成、真实扣费、Blender 导入或视觉质量测试。0.1.13 尚未安装或公开发布，源码、包、运行实例与 GUI 状态分别取证。下列 0.1.12 及更早段落保留历史事实，不能移作海外验证。

## 0.1.12 既有证据与文档修订（2026-10-20）

该历史时点运行版本为 **0.1.12**；当次是离线发行候选的文档修订，不新增厂商、收费操作或财务迁移。下文0.1.10及上传失败段落保留各自历史时点，不代表当前Q43仍未恢复。

- Q43原预约已在0.1.12完成一次真实恢复、结算20积分、下载、Blender导入及独立重开；原attempt、额度和次数保持，旧Q42未知记录与海外Q44独立预约没有被释放。依据 `work/audit/<batch>/`。
- 0.1.12/Q43可见GUI读取→单次采用→原生Save As→原生Open重开已有本例证据，独立36项内容检查通过。原启动Scene缺采用前完整数值基线，完整历史保护not_proven；不能由成员存在外推全部属性保护。依据 `work/audit/<batch>/`。
- 本例整角色静态几何、UV／材质和腰带／扣件有限候选已交付，用户艺术选用pending，近景腰袢棕斑／边缘锯齿／后腰金点仍在；不证明动画、任意姿态或跨类型生产质量。依据 `work/audit/<batch>/`。
- 当前本机公共CLI为0.76.0；精确实现SHA由当前 `modeling describe` 和本次依赖合同确认。ZIP不捆绑CLI／Python／Blender；历史公开CLI或只拷贝几个modeling文件不足以满足依赖。

上述审计路径是来源引用，模型、生产证据、账本、账号与Wiki不在产品ZIP中；有些路径只在原制作机可用。本地发行候选外层的依赖与迁移说明单独列出精确身份和未验范围。软件许可不授予参考或生成资产权利。

## 增量账本原预约恢复

`resume_pre_submit`新增受限ledger1.2分支：恢复声明schema1.1必须显式含`ledger_schema_version: "1.2"`，旧声明schema1.0仍仅用于普通ledger1.0。完整验证增量四份不可变证据和全部旧有序前缀后，只允许`outstanding_increment.new_operation`对应的唯一新增、未认领reserved行。恢复沿用原attempt、原20积分预约与原请求，不新增费用次数或额度；全部旧行及冻结unknown保持原样。根证据在整个恢复作用域持有，claim/freeze在写账前验证候选及非目标保护。

该入口仍要求真实明确的一次恢复批准、原owner停止和generation POST未开始的有据核实；上传成功不替代此批准。认领后失败/取消保留unknown与预约，成功受理先持久保存task定位；禁止第二次恢复。新范围的真实执行与安装结论以本批验收回执为准：`work/audit/<batch>/`，不能仅由源码版本声称已完成生成。

## 原图上传修复

普通生成和显式提交前恢复共用新的PNG上传通道：向同一账号的 `/v3/files/presign` 发送小JSON，再以独立、无API密钥的HTTPS PUT将原图字节直接上传至官方存储。输入、图像SHA、模型和生成参数不变；只有完整发送并收到存储端HTTP200才返回文件令牌。固定16KiB块、空闲超时30秒、单图总时限180秒，逐块检查取消；失败保留安全阶段、发送量和状态，不自动重试或回退。签名URL、token、授权头和远端原文不进入日志。

2026-10-17中国站生产上传实现完成正背两张原始PNG（1,667,121 / 1,638,049字节），分别约52/93秒收到HTTP200；海外官方直传探针也成功。旧单包发送的20/45秒超时无法覆盖这种慢速但仍有进展的链路。官方multipart格式未发现编码错误，底层慢速网络具体原因尚未确定。完整验证、安装与版本身份见 `work/audit/<batch>/` 最终回执；上传成功不代表新模型生成或角色质量通过。

本版沿用公共CLI作业和财务合同，没有新增自动生成/重传授权。历史Q42/Q43/Q44账与预约保持；上传token不清除unknown、不释放预约或允许重复生成。外层公共作业timeout须覆盖全部图像和后续API请求；两图上传上限合计360秒，另留API时间。使用匹配CLI源码和当前 `modeling describe` 实现SHA，不能只提高底层时限而沿用过短的外层作业时限。

本包同时纳入已有 `outstanding_increment.py`，保证账本1.2所需模块完整；其合同仍冻结全部旧行，不支持任意旧unknown解冻/绑定/结算。海外正式provider、真实生成/扣账与完整角色交付按各自范围验收。

## 0.1.10及更早的历史范围

本版新增 `resume_pre_submit`：仅manifest1.1、显式tripo-cn，在调用者取得新的明确恢复批准、核实原owner已停止且generation POST从未开始后，复用原reserved attempt并只claim一次。原批准、当前账SHA、原规范请求/输入、旧实现身份及本地证据均须匹配；SHA只证明完整性，不认证人的授权或替代事实核实。用 `modeling describe --operation resume_pre_submit|pre_submit_recovery_statement --schema` 分别发现动作和恢复声明。Q41零重试及原20积分预约不构成恢复授权。

上传HTTP403/429保留原预约；generation POST不明保留unknown，不自动重发、释放或回滚。受理后确认账写入失败时，失败定位保留已验证accepted task ID与独立acceptance回执路径/预期SHA；`acceptance_receipt_persisted=false`仅为预期完整性目标，不表示文件已存在、完整或fsync成功。该观测不绑定unknown、不结算或授权再次恢复。安全HTTP诊断只输出白名单状态/业务码、固定类别和可选request_id SHA，不保留远端原文、token或URL。

本版恢复30项离线受控测试通过，安全诊断15项及公共CLI受控取证通过；既有26项回归25通过，唯一最低价格文案断言失败与冻结0.1.9的 `_submission_inputs` AST相同，未改原测试迁就。以上均禁真实网络/凭据；真实恢复、真实API、安装/启用及新增角色质量验证为not_run。不能据此解释B2真实上传根因或宣称其已恢复。CLI保持0.74.0，实现由独立源码SHA绑定；版本更新不代表安装完成。

新增 `h31_parts_multiview`，仅显式 manifest1.1、provider=tripo-cn，固定H3.1双PNG front/back与 texture=false、pbr=false、generate_parts=true，标准几何默认。规范请求不接任意参数或seed；新SHA独立版本域包含固定厂商/模型/wire选项与输入身份，旧六类SHA及manifest1.0语义保持。

H2于2026-10-14完成一次真实公共 submit→query→download→import 与独立重开，实调40积分、task type为multiview_to_model，GLB观察到12个网格对象。这是具名单例技术链实证；隐藏人体、服装层次及重复工具包等语义质量partial_fail，因此没有执行条件20积分HD贴图，分件贴图后结构保持not_run。不保证任意输出名称、层级、完整角色还原或动画拓扑。

40积分文档最低预约为20几何+20分件；H2观察消费恰为40，两者分别记录，不构成永久价格或云端硬扣费保证。成功同账parts生成父可按真实条件批准使用现有texture_v35；complete仍只接受segment父。legacy ledger1.1继续仅旧三类generation，不扩张历史授权。

这是独立本地发行候选；正式安装状态以独立交付证据为准，不能由源码/包版本推断已升级，也未公开发布。以下0.1.8内容保留既有基础及历史验证边界，H2不能外推完整角色或全操作通过。

外部模型生成与 Blender 候选交接：公共 CLI 负责请求、预算、已有任务恢复和后台保存，Blender 面板供核对与接管；单一主技能组织参考、候选比较、局部制作、材质协作和交付。复杂主体由外部提供商生成，绑定与动画交给专项工具。

本地已验环境为 Windows、Blender 5.2.1 LTS/build `9e2066aef7ef`。插件最低版本要求为5.2.0，尚未据此证明所有5.2版本或跨平台制作兼容。本轮开发取证始于CLI0.73.0，后续共享源码升至0.74.0并完成定向本地消费者验证；必须使用含本版 modeling 合同的匹配源码/分发，版本号本身不足以证明兼容。安装前先执行 `modeling describe` 核对可用操作与实现身份，不用历史公开CLI版本替代。

## 能力与证据

| 路线 | 当前范围 | 验证边界 |
| --- | --- | --- |
| 本地GLB导入 | 嵌入资源、静态未绑定GLB，最大256MiB；新blend与多视角预览 | 保存/新进程重开、几何UV材质打包图像保留已验；不支持required glTF extensions、骨骼/动画或全部glTF语义 |
| Tripo中国 | 固定v3 API，H3.1单图/正背双图、P2正背双图、分件、原任务贴图、全件补全 | H3.1公共收费生成/查询/下载真实链已有案例；P2/分件/贴图/补全历史服务调用与公共适配器离线验证分列，不声明公共收费全操作都已实跑 |
| Meshy | manifest1.1显式厂商、五类已有任务端点GET | 离线只读适配已验；真实账号、生成提交、下载、费用账和质量未验/未实现，不自动切换厂商 |
| 原任务恢复 | 查询、unknown有据绑定、下载checkpoint/partial、有限批量 | 保留预约/源身份，accepted任务不再次POST；受控限流/过期/取消恢复不等于生产云故障或退款保证 |
| 本地角色制作 | 通过技能交给已有Blender/材质工具作有界可逆整理 | 有个案分袖、身体服装适配与眉区浅改；这些native审计方法不是通用自动分件、合身、重拓扑或修脸接口 |

API成功、对象数量、闭合边界和保存成功分别不等于参考还原、完整人体、独立服装或可动画变形。真实角色仍有制作限制；H1眉区局部改善后，眼部神态和完整参考还原仍partial_fail。材质缺少与几何开合分别检查，不能靠纹理假造不存在的结构。文本输入、更多视图/版本、完整第二厂商、写实、复杂硬表面及实时派生保留为后续目标。

## 同账追加后处理批准

0.1.8新增两个纯本地公共操作，仅manifest1.1、`provider=tripo-cn`：

- `approval_append_prepare`：输入当前原账的 `source_descriptor` 和规范请求JSON的 `request_descriptor`。生成可审阅计划和SHA引用，不修改原账、不创建approved文件或财务attempt。
- `approval_append_apply`：同一source/request另加调用者记录真实用户批准的 `authorization_descriptor`。只在原账路径追加一个精确请求批准，保留旧operations有序前缀、总额/次数/厂商/上传边界、全部财务及历史字段。

普通ledger1.0支持当前六类操作。生成完成后取得真实父task_id，再准备segment/texture；complete必须来自同账成功segment。父任务必须是已成功且结算的current attempt，外部GET和legacy_history不能冒充父。既有ledger1.1保留独立generation-only限制，对后处理在prepare早拒；旧研究迁移辅助入口仍保持原范围，不借此改写历史。

所有attempt须终态并有费用回执，无halted/unknown，且原上限内还有额度与次数。新增单次预留不能低于已观察价格下限或超过原剩余额度；价格观察不是服务端硬扣费保证。准备/应用均不解析凭据、不上传、不POST、不结算或自动重试。调用者只能记录已有真实授权；批准SHA是完整性证据，不能证明人的身份。

应用前重读精确源SHA，合作路径锁与证据FileGuard保护本次CAS，独占保留完整旧字节及prepared/applied回执。不能承诺抵御非合作writer的OS原子CAS或断电。在替换后发生I/O异常或取消时，失败报告保留 `approval_recovery`、before/expected-after SHA及备份/准备回执引用；先核对当前账，绝不自动恢复旧财务快照。

```powershell
& '<CLI根>\blenderctl.ps1' modeling describe --operation approval_append_prepare --schema
& '<CLI根>\blenderctl.ps1' modeling describe --operation approval_append_apply --schema
& '<CLI根>\blenderctl.ps1' --jobs-dir '<独立作业目录>' request '<UTF-8请求JSON>'
```

完整参数、授权结构和父任务合同由当前describe/Schema给出。普通生成和后处理仍分别submit/query，新增操作只闭合同账动态批准接续，不是自动生成→分件的DAG或无限批量流程。新费用/素材/轮数必须在实际授权内。

## 未决原账的显式增量（源码候选）

`outstanding_increment_prepare` / `outstanding_increment_apply` 是仅本地的 manifest1.1 / tripo-cn 入口。它们仅将一个普通 ledger1.0 迁移为 ledger1.2，完整冻结全部旧记录（包括一个 unknown 预约），将原上限精确增加20积分和1次，只批准一个 SHA 绑定的独立标准生成请求。旧1.0/1.1一般守卫不放宽；原生分件、后处理、再次增量和旧unknown结算/绑定不在此合同内。P2最低价高于20，会被明确拒绝。

apply输入的授权JSON须包含 `schema_version: "1.0"`、`approved: true`、`kind: "outstanding_increment"`、新的 `approval_id`、精确 `source_descriptor` / `request_descriptor`、`increment_credits: 20`、`increment_attempts: 1`、`new_operation`（operation_id、operation、request_sha256、max_credits=20）及 `frozen_attempt_ids`。调用者记录真实人类批准；SHA仅证明文件完整性。apply返回另外持久创建的普通 `authorization_descriptor`，供这个精确请求的submit使用。

1.2每次读取及候选写入都验证原账完整字节备份、增量授权、请求及派生批准四份证据，不能清理这些引用。仅允许旧冻结unknown与一个新未终态并存，新操作预留一次即消耗次数；上传失败也不释放预约或自动重试。备份与prepared/applied回执用于核对，不得回滚后续财务状态。保证面是合作路径锁、写前SHA与文件身份保护，未保证任意外部写者或断电的原子CAS。

**历史时点：0.1.12原预约恢复之前。** 2026-10-17核心14项、独立公共CLI及故障/并发负例通过。Q43在CLI0.75.0源码合同实际迁移并reserve一次，但图片上传timeout，未进入模型生成POST；没有新模型或扣费回执。Q43交付时正式安装为0.1.10，旧包拒绝1.2；0.1.11纳入相应模块，安装以本版回执为准。保留未知/预留状态，不把本例当生成恢复成功。证据：`work/audit/<batch>/`。

## 恢复与有限批量

`submit_batch`接收1–8个各自已批准请求，在唯一原账下串行执行，显式给task GET次数/间隔；复用原accepted task，不再次POST。unknown/reserved/submitting、失败或halted先停止恢复。`download_batch`接收1–16个已有task，逐项及总字节有上限，首失败停止并保留已完成输出。长批显式设置适当公共timeout，不将unknown或未完成状态伪装为成功。

`query_batch`对1–16个唯一已有task各GET一次，不自动轮询或重试。HTTP429只给安全类别与有限延迟提示；收费POST不明仍保留预约。下载401/403/404/410只说明当前访问不可用，不单凭状态认定过期；新同task下载job显式再GET当前URL，续传须SHA钉住partial/checkpoint、强ETag和精确Range/长度。签名URL、响应体、授权头不落盘。

`bind_unknown`仅在操作者已有证据核实原请求与task对应时执行一次GET绑定，不新增次数、不释放预约；后续query才依终态回执结算。不能按类型/时间猜任务，不能复制旧账或换路径重置消费。云取消/退款、真实未知POST与跨机器恢复按实际证据另验。

## 安装与接管

插件ZIP从Blender Preferences → Get Extensions → Install from Disk安装；启用后在3D View的N侧栏使用Modeling Workflow。面板读取已验证的 `modeling-report.json` 后显式采用到新场景，原场景保留且不会自动保存，接管后需另存。报告/模型自验收后变化时重新核对；注册通过不代替实际可见面板或GUI状态观察。

插件本身可读取既有候选报告；云操作和后台制作依赖匹配的公共CLI和用户已有Blender。ZIP不捆绑另一套作业系统、运行时或账户，不自动下载/安装依赖。主技能为 `blender-modeling-workflow`，内部按需读取阶段指南；已有参考、网格或task可从对应阶段进入。

## 许可与发布边界

软件与配套技能使用GPL-3.0-or-later，见各包LICENSE。原创实现，未复制Charakuru代码、Skills或donor。软件许可不授予生成资产权利；云输出用途以实际账号/入口/条款及参考来源为准。本批已付费developers账号的普通个人/商业作品用途有适用协议依据，不外推免费输出、客户私密素材或独占权。

发行清单只收产品源码、文档、Schema与许可，不含账号/密钥、生产素材、模型、账本、WM/Wiki、私有审计、缓存或运行二进制。可重复安装、实际CLI消费者、恢复负例、源码/ZIP/SHA以及尚未验证的范围分别列明。上传与公开发布另由用户作最终决定。
