# 第 03 章　从 RAW 到图像：可解释的 ISP

回到第 1 章的窗边人像。这次保持采集不变，只改变处理设置：同一份 RAW 可以得到较暖或较冷的面部、更明亮或更深的暗部，以及较柔和或带亮边的轮廓。要解释这些差异，需要知道每一步收到什么数据、改变什么量，以及什么信息仍然来自采样、什么信息经过了估计。本章沿着一条最小图像信号处理流程（image signal processing pipeline，ISP pipeline）跟踪像素，把第 2 章的 RAW 输入契约延伸到显示图像。

**学习目标**

完成本章后，你应能够：

1. 说明主要 ISP 模块的输入、输出、作用与失效情况，区分采样校正、缺失颜色估计、图像增强和输出表示。
2. 跟踪一个像素从 Bayer RAW 到线性 RGB、编码 RGB 的变化，记录数据域、通道、范围和裁剪位置，并解释 Y′CbCr 输出所需的额外约定。
3. 构建或按给定规则执行一个最小教学 ISP，通过逐阶段记录和单项消融，诊断至少一种错误设置并说明证据边界。

本章需要第 1、2 章的数组、黑白电平、Bayer 相位和噪声概念。邻域滤波在 3.5 节从小数组讲起。标有“研究生讨论”的段落分析顺序、非线性和量化。算例、颜色矩阵和 L03 数据均为教学设计，不是某款手机的标定或测量结果。基础路线使用固定参数；自动白平衡、画质评价、HDR 和学习型 ISP 分别在第 6、7、8、14 章展开。

## 3.1 RAW 到显示图像的数据域

### 3.1.1 从输入契约开始

第 2 章把 RAW 解释为“码值加元数据”。读取前必须核对尺寸、有效区域、位深、存储布局、Bayer 相位和黑白电平。处理程序还需要知道输入已经完成哪些步骤：原始码值、已扣黑的码值和归一化采样不能共用一个未注明状态的入口。

本章从已解包的单通道整数数组开始。设高度、宽度分别为 <!-- inline-equation-source $`H`$ --><img src="../figures/equations/ch03-inline-44bd7ae60f478fae.png" width="19" height="19" alt="H">、<!-- inline-equation-source $`W`$ --><img src="../figures/equations/ch03-inline-fcb5f40df9be6bae.png" width="21" height="19" alt="W">，数组形状为 <!-- inline-equation-source $`H\times W`$ --><img src="../figures/equations/ch03-inline-f293fd22c4378a99.png" width="55" height="19" alt="H\times W">。Bayer 相位决定每个位置测得的颜色。例如 RGGB 的左上角四个位置依次为红、绿、绿、蓝。位置上的一个数不构成完整 RGB，另外两个颜色分量需要估计。

最小流程先校正偏置，再重建颜色、调整固定增益与颜色关系，最后转换为指定输出表示。图 3-1 将图像流与参数来源分开。

```mermaid
flowchart LR
    A["RAW 码值<br/>H×W"] --> B["扣黑及归一化<br/>Bayer 浮点采样"]
    B --> C["双线性去马赛克<br/>传感器线性 RGB"]
    C --> D["固定白平衡<br/>线性 RGB"]
    D --> E["颜色矩阵<br/>目标线性 RGB"]
    E --> F["固定色调、范围限制<br/>输出编码与量化"]
    F --> G["编码 RGB<br/>保存与统一显示"]
    P["输入契约：相位、黑白电平"] -.-> B
    P -.-> C
    Q["教学配置：WB、CCM、输出约定"] -.-> D
    Q -.-> E
    Q -.-> F
```

*图 3-1　最小教学 ISP 的图像流与参数流。固定 WB 在去马赛克后应用，便于逐像素核对；顺序的条件在 3.6 讨论。*

### 3.1.2 两种线性 RGB

去马赛克得到的三个通道仍体现传感器滤光片和响应，它们属于**传感器线性 RGB**。不同传感器看到同一物体时，三个数未必相同。若需要向共同目标颜色空间输出，应在明确标定条件下把它变换为**目标线性 RGB**。本章的合成数据直接规定这项变换，不假装具有实物相机的光谱标定。

“线性”描述数值与信号量的关系，不能单独指定颜色空间。一个归一化数组在未裁剪的假设下，信号加倍时数值加倍；但它的三个通道究竟表示传感器响应，还是 sRGB 原色下的线性分量，仍需另行声明。

例如，同样的 <!-- inline-equation-source $`(0.2, 0.3, 0.1)`$ --><img src="../figures/equations/ch03-inline-393277f7e54de95a.png" width="93" height="23" alt="(0.2, 0.3, 0.1)">，若目标原色或白点不同，不能直接解释为同一种颜色。后续输出编码还会改变数值与线性信号的关系。ICC 的 sRGB 说明同时定义原色、白点与传递函数，说明“RGB”这个名字本身不够 [2]。

### 3.1.3 编码 RGB、Y′CbCr 与文件

对目标线性通道 <!-- inline-equation-source $`C`$ --><img src="../figures/equations/ch03-inline-6b23c0d5f35d1b11.png" width="17" height="20" alt="C"> 施加输出编码后，本章记为 <!-- inline-equation-source $`C′`$ --><img src="../figures/equations/ch03-inline-d7c3e4828c201fc2.png" width="22" height="20" alt="C′">；三个通道为 <!-- inline-equation-source $`R′、G′、B′`$ --><img src="../figures/equations/ch03-inline-f6a3d7ae378faef7.png" width="71" height="22" alt="R′、G′、B′">。例如 sRGB 使用分段传递函数，具体公式见 3.5.3。两个都被称为 RGB 的数组，一个在线性域，另一个在编码域，不能直接用同一个误差定义比较。

YUV 常作为工程统称；这里用 **Y′CbCr** 指亮度相关分量和色差分量的数字表示。其矩阵系数、范围、色度采样位置和内存布局分别需要说明。3.5.4 用 BT.601 的系数作一个独立教学例子；L03 的必做输出仍为编码 RGB。

保存文件又是另一层约定：容器、压缩、颜色说明与像素布局都会影响后续读取。L03 为避免图像库依赖，使用 PPM 作为教学查看文件，并在配置中另存“按 sRGB 解释”的约定。PPM 本身不嵌入本实验的颜色配置，查看器行为仍需核对；数值评价使用阶段数据，不从截图反推线性信号。

### 3.1.4 跟踪表比变量名更可靠

| 阶段 | 形状／通道 | 数据域与尺度 | 必须保留的说明 |
|---|---|---|---|
| 解包 RAW | H×W，单采样 | 整数 DN | 位深、黑白电平、CFA、有效区域 |
| 扣黑及归一化 | H×W，单采样 | Bayer 浮点；无量纲 | 已完成扣黑，负值及原始饱和掩码 |
| 去马赛克 | H×W×3，R/G/B | 传感器线性 RGB | 相位、插值、边界规则 |
| 固定 WB | H×W×3，R/G/B | 经通道增益的线性 RGB | 三个增益、应用位置 |
| CCM | H×W×3，R/G/B | 目标线性 RGB | 矩阵方向、目标空间、参数来源 |
| 输出编码 | H×W×3，R′/G′/B′ | 指定传递函数；浮点 [0,1] | 色调曲线、范围限制、编码函数 |
| 量化 | H×W×3，三个整数 | 本章 8 位，0—255 | 舍入、布局、输出颜色约定 |

*表 3-1　最小 ISP 阶段契约。前四个浮点阶段不因显示需求立即裁剪。*

**课堂练习 E01：跟踪数据域。** 一份文件注明“RGGB，12 位，黑电平 64、白电平 4095”；另一个数组注明“已经扣黑并归一化”。为两者各写出进入图 3-1 的位置。再说明，把两个数组都命名为 `raw` 会隐藏什么错误。

## 3.2 黑电平、坏点与镜头阴影

### 3.2.1 扣黑只执行一次

复用第 2 章式（2-8），对原始码值 <!-- inline-equation-source $`v`$ --><img src="../figures/equations/ch03-inline-4c94485e0c21ae6c.png" width="12" height="15" alt="v"> 执行：

<!-- equation-source
$$
x=\frac{v-b}{w-b}\tag{3-1}
$$
-->
<img src="../figures/equations/ch03-3-1.png" width="174" height="59" alt="式（3-1）：x=\frac{v-b}{w-b}">

<!-- inline-equation-source $`b、w、v`$ --><img src="../figures/equations/ch03-inline-dc34ab73724ab43d.png" width="46" height="22" alt="b、w、v"> 的单位均为 DN；<!-- inline-equation-source $`x`$ --><img src="../figures/equations/ch03-inline-2d711642b726b044.png" width="14" height="15" alt="x"> 无量纲。这里采用固定标量黑白电平，是教学简化。实际输入若提供逐通道或每帧电平，契约应注明其坐标与对应关系。

**算例 3-1：同一个码值，错误出在哪里。** 取 <!-- inline-equation-source $`v = 100、b = 64、w = 4095`$ --><img src="../figures/equations/ch03-inline-3db2dc73d25619c6.png" width="182" height="22" alt="v = 100、b = 64、w = 4095">，正确结果为 <!-- inline-equation-source $`36/4031 \approx 0.008931`$ --><img src="../figures/equations/ch03-inline-affecbf9678e61d8.png" width="142" height="23" alt="36/4031 \approx 0.008931">。误把黑电平设为 80 时得到 <!-- inline-equation-source $`20/4015 \approx 0.004981`$ --><img src="../figures/equations/ch03-inline-55ad11bd3a635ebc.png" width="142" height="23" alt="20/4015 \approx 0.004981">；若对已经归一化的 0.008931 再当作 DN 扣黑，则得到约 −0.015875。前者是参数错误，后者是输入阶段错误，都可能使暗部变暗，但检查方法不同。

位置低于黑电平时保留负值，避免在均值计算前截断噪声。原始码值达到白电平时记录饱和掩码；后续把它压暗，并不能恢复已经丢失的高光差异。输出阶段出现小于 0 或大于 1 的分量，还可能来自增益和矩阵运算，应另记为处理范围事件。

### 3.2.2 已知坏点与同色邻域

坏点校正（defective pixel correction，DPC）需要缺陷依据。本章提高路线提供已知坐标表，只在这些位置替换值。Bayer 域相邻一格往往是不同颜色，因此不能直接拿上下左右四个采样平均来替换一个红采样。

**算例 3-2：替换一个已标注红坏点。** 一个内部红采样被标注为缺陷；距离它两格的左、右、上、下红采样，扣黑后分别为 240、260、250、250 DN。简单替换值为 250 DN。若改用紧邻绿色采样，其平均值可能是 440 DN，得到的红色信息已经被不同响应的通道污染。这个同色平均还假定邻域变化平缓；边缘处需要另外检查。

一个孤立亮点也可能是小灯、反光或星点。若把所有局部极大值都替换，真实细节会一起消失。动态缺陷检测需结合重复帧、邻域结构或温度／增益条件，本章只讨论这种失效情况。饱和掩码、缺陷表和低于黑电平的掩码保持分开。

### 3.2.3 镜头阴影是空间增益

镜头阴影校正（lens shading correction，LSC）用空间相关、可能逐通道不同的增益补偿响应不均匀。教学形式为：

<!-- equation-source
$$
y_c(p)=g_c(p)\,x_c(p)\tag{3-2}
$$
-->
<img src="../figures/equations/ch03-3-2.png" width="236" height="38" alt="式（3-2）：y_c(p)=g_c(p)\,x_c(p)">

<!-- inline-equation-source $`p`$ --><img src="../figures/equations/ch03-inline-148de9c5a7a44d19.png" width="13" height="18" alt="p"> 表示像素坐标，<!-- inline-equation-source $`c`$ --><img src="../figures/equations/ch03-inline-2e7d2c03a9507ae2.png" width="11" height="15" alt="c"> 表示该位置对应的颜色，增益 <!-- inline-equation-source $`g_c`$ --><img src="../figures/equations/ch03-inline-a4676088e867baee.png" width="19" height="18" alt="g_c"> 无量纲，输入已扣黑。标定表必须对应同一有效区域、尺寸和相位。若用稀疏网格插值，还需记录网格位置与插值方式。

这项操作改变数值幅度，不移动坐标。径向畸变和不同颜色边缘错位需要几何模型；它们不由式（3-2）的逐点乘法直接解决。实际校正也不能简单把“边角较暗”全归因于镜头：场景照明本来就可能不同。

### 3.2.4 变亮后的噪声

若一个采样的均值为 <!-- inline-equation-source $`\mu`$ --><img src="../figures/equations/ch03-inline-492247e1bab15272.png" width="14" height="18" alt="\mu">、噪声标准差为 <!-- inline-equation-source $`\sigma`$ --><img src="../figures/equations/ch03-inline-9c3245dfb4ac54c1.png" width="14" height="15" alt="\sigma">，乘固定正增益 <!-- inline-equation-source $`g`$ --><img src="../figures/equations/ch03-inline-cd0aa9856147b6c5.png" width="12" height="18" alt="g">，在没有裁剪和量化的条件下：

<!-- equation-source
$$
\text{均值}=g\mu;\quad \text{标准差}=g\sigma;\quad \text{方差}=g^2\sigma^2;\quad \mathrm{SNR}=\mu/\sigma\tag{3-3}
$$
-->
<img src="../figures/equations/ch03-3-3.png" width="524" height="41" alt="式（3-3）：\text{均值}=g\mu;\quad \text{标准差}=g\sigma;\quad \text{方差}=g^2\sigma^2;\quad \mathrm{SNR}=\mu/\sigma">

**算例 3-3：边角增益为 2。** 输入信号 100 DN、标准差 5 DN，校正后信号 200 DN、标准差 10 DN、方差 100 DN²；SNR 仍为 20。边角更亮，已有噪声也更明显。这与第 2 章“增益改变数值，信息量还需单独判断”的结论衔接。

若增益来自不准确标定，还会增加空间或颜色偏差。若增益把结果推到输出上限，裁剪又会破坏式（3-3）的条件。评阅时应同时看校正目标和这些代价。

**课堂练习 E02：校正与噪声。** 对 <!-- inline-equation-source $`v = 164、b = 64`$ --><img src="../figures/equations/ch03-inline-085503477cfc2d02.png" width="109" height="22" alt="v = 164、b = 64">，先在扣黑 DN 域求信号，再乘阴影增益 1.5。原噪声标准差为 4 DN，计算输出标准差和方差。解释为什么重复扣黑不能当作更强的校正。

## 3.3 去马赛克与插值伪影

### 3.3.1 一个采样与三个颜色

去马赛克（demosaicing）为每个位置构建完整 RGB：保留已观测颜色，估计另外两个颜色。这项任务与 CH02 的 remosaic 区分：后者重排阵列布局，前者补齐每个位置的颜色分量。双线性方法独立地从附近同色采样估计缺失颜色；原始论文的介绍与规则见 [3]。

```text
RGGB；行、列均从 1 开始：
         列1 列2 列3 列4
行1       R   G   R   G
行2       G   B   G   B
行3       R   G   R   G
行4       G   B   G   B
```

*图 3-2　RGGB 的位置关系。L03 程序内部使用从 0 开始的索引，原点仍是左上角。*

### 3.3.2 三类位置的双线性规则

设扣黑、归一化后的 Bayer 值为 <!-- inline-equation-source $`x(i,j)`$ --><img src="../figures/equations/ch03-inline-8a531777779c49b2.png" width="45" height="23" alt="x(i,j)">。在一个内部红位置：

<!-- equation-source
$$
\begin{aligned}
R&=x(i,j)\\
G&=\frac{x(i-1,j)+x(i+1,j)+x(i,j-1)+x(i,j+1)}{4}\\
B&=\frac{x(i-1,j-1)+x(i-1,j+1)+x(i+1,j-1)+x(i+1,j+1)}{4}
\end{aligned}\tag{3-4}
$$
-->
<img src="../figures/equations/ch03-3-4.png" width="639" height="127" alt="式（3-4）：\begin{aligned} R&amp;=x(i,j)\\ G&amp;=\frac{x(i-1,j)+x(i+1,j)+x(i,j-1)+x(i,j+1)}{4}\\ B&amp;=\frac{x(i-1,j-1)+x(i-1,j+1)+x(i+1,j-1)+x(i+1,j+1)}{4} \end{aligned}">

内部蓝位置交换红、蓝角色。内部绿色位置需要区分所在行：在红色所在的行，左右两格是红采样，上下两格是蓝采样；在蓝色所在的行，方向相反。表 3-2 将四种相位位置全部列出。

| RGGB 内部位置 | 保留值 | 红色估计 | 绿色估计 | 蓝色估计 |
|---|---|---|---|---|
| R | R | 自身 | 轴向四点平均 | 对角四点平均 |
| G，位于 R 行 | G | 左右两点平均 | 自身 | 上下两点平均 |
| G，位于 B 行 | G | 上下两点平均 | 自身 | 左右两点平均 |
| B | B | 对角四点平均 | 轴向四点平均 | 自身 |

*表 3-2　双线性内点规则；每项只使用对应颜色的观测。*

**算例 3-4：重建 (2,2)。** 使用 L03 部分 A 的数组，该位置是蓝采样。扣黑后的对角红采样为 256、272、240、264 DN，轴向绿采样为 448、444、452、440 DN，中心蓝采样为 126 DN。因此 RGB 在扣黑 DN 尺度上为 <!-- inline-equation-source $`(258, 446, 126)`$ --><img src="../figures/equations/ch03-inline-b838d4d64e8c7df6.png" width="103" height="23" alt="(258, 446, 126)">，归一化后为 <!-- inline-equation-source $`(258,446,126)/4031 \approx (0.064004,0.110643,0.031258)`$ --><img src="../figures/equations/ch03-inline-7f0562c15e0d16c4.png" width="373" height="23" alt="(258,446,126)/4031 \approx (0.064004,0.110643,0.031258)">。红、绿是估计，蓝来自中心采样；这三个数并不具有相同的观测身份。

### 3.3.3 边界与裁剪相位

边界外没有采样，必须给出规则。可用只保留有效同色邻域并重新归一化，也可定义延拓。本章 L03 固定采用**不重复边缘像素的镜像延拓**：长度为 <!-- inline-equation-source $`n`$ --><img src="../figures/equations/ch03-inline-1b16b1df538ba12d.png" width="14" height="15" alt="n"> 的轴，索引 −1 映射到 1，索引 <!-- inline-equation-source $`n`$ --><img src="../figures/equations/ch03-inline-1b16b1df538ba12d.png" width="14" height="15" alt="n"> 映射到 <!-- inline-equation-source $`n-2`$ --><img src="../figures/equations/ch03-inline-cf7e2b71151c83db.png" width="42" height="20" alt="n-2">。镜像映射保持索引奇偶性，使所需位置仍来自同色采样。最小数组各轴至少为 2。

例如，左上红位置 (1,1) 的上、左两个绿色邻居分别由 (2,1)、(1,2) 镜像得到，四点平均中它们各出现两次。把整张 Bayer 数组按普通“重复边缘值”填充，会把红采样复制到本应绿色的位置，必须另行处理。

裁剪后的相位也会变：原 RGGB 图若从原来的 (1,2) 开始裁剪，新左上角为绿色，新 2×2 为 GRBG。若从 (2,1) 开始，则为 GBRG；从 (2,2) 开始为 BGGR。输入的行列起点及相位应一起更新。

**算例 3-5：读错相位。** 对同一数组，从 RGGB 改为 BGGR，只改变解析声明。算例 3-4 的去马赛克结果会交换红蓝，变为 <!-- inline-equation-source $`(126,446,258)/4031`$ --><img src="../figures/equations/ch03-inline-59e6c99615c11db3.png" width="143" height="23" alt="(126,446,258)/4031">。这发生在固定 WB 之前；加上固定增益之后，偏色又被放大或重新组合。不能从最终偏色直接断言只有 WB 错了。

**课堂练习 E03：重建内点并预测。** 独立完成算例 3-4，再按表 3-2 计算 (2,3) 的 RGB。预测读错为 BGGR 后，哪些输出分量交换、哪些中心采样仍被保留。

### 3.3.4 斜边与细纹理为何困难

双线性方法把邻域变化解释为平滑变化。若邻域横跨强边缘，两侧信号会混合；如果细纹理接近或超过颜色采样的可辨频率，不同通道还会给出不一致估计，出现拉链、伪色或细节损失 [3]。

这些伪影要在同一缩放、同一裁剪下检查。单独放大某个结果或只展示平坦色块，会掩盖高频区域的问题。L03 把中性块、斜边和一像素宽条纹放在同一生成场景中，让学生观察同一个方法的成功与失败。

边缘感知方法根据方向选择邻域，或利用通道间关系；更好的线性滤波也可扩大支持域并加入跨通道校正 [3]。这些方法改变了假设和计算，不能从“算法更复杂”直接推出每个场景更好。研究扩展应先固定输入、边界、颜色处理和评价，再替换一个去马赛克模块。

## 3.4 固定白平衡与颜色矩阵

### 3.4.1 给定白平衡增益

白平衡（white balance，WB）在这里表示施加给定通道增益。自动白平衡（auto white balance，AWB）则需要依据场景估计参数；本章不从图像求增益。对传感器线性 RGB 列向量 <!-- inline-equation-source $`r`$ --><img src="../figures/equations/ch03-inline-454349e422f05297.png" width="12" height="15" alt="r">，定义：

<!-- equation-source
$$
u=Dr;\quad D=\mathrm{diag}(g_R,g_G,g_B)\tag{3-5}
$$
-->
<img src="../figures/equations/ch03-3-5.png" width="336" height="38" alt="式（3-5）：u=Dr;\quad D=\mathrm{diag}(g_R,g_G,g_B)">

增益为正、无量纲。本章两个绿色位置共用同一个增益；若实际数据给出两个不同绿色增益，这个三通道简化需要重新检查。AOSP 的颜色校正说明给出了 Bayer 域四通道增益与去马赛克后 3×3 矩阵的约定 [4]；本章后置固定 WB 是便于手算的教学选择，等价条件在 3.6.3 讨论。

**算例 3-6：一个中性块和一个采样点。** 取 <!-- inline-equation-source $`D = \mathrm{diag}(1.5,1,2)`$ --><img src="../figures/equations/ch03-inline-13da5a44a74d23d2.png" width="132" height="23" alt="D = \mathrm{diag}(1.5,1,2)">。教学中性块的传感器 RGB 为 <!-- inline-equation-source $`(0.08,0.12,0.06)`$ --><img src="../figures/equations/ch03-inline-69224a6254b1e22c.png" width="117" height="23" alt="(0.08,0.12,0.06)">，乘增益后得到 <!-- inline-equation-source $`(0.12,0.12,0.12)`$ --><img src="../figures/equations/ch03-inline-77ecc93c39ba1161.png" width="117" height="23" alt="(0.12,0.12,0.12)">。这是生成模型指定的中性关系，不能由任意彩色场景的平均值证明光源真值。算例 3-4 的像素则变为 <!-- inline-equation-source $`(387,446,252)/4031 \approx (0.096006,0.110643,0.062515)`$ --><img src="../figures/equations/ch03-inline-6b15ee595dfa2c0a.png" width="373" height="23" alt="(387,446,252)/4031 \approx (0.096006,0.110643,0.062515)">。

### 3.4.2 颜色矩阵混合通道

颜色校正矩阵（color correction matrix，CCM）把增益后的传感器通道组合为目标线性 RGB：

<!-- equation-source
$$
z=Mu=MDr\tag{3-6}
$$
-->
<img src="../figures/equations/ch03-3-6.png" width="218" height="38" alt="式（3-6）：z=Mu=MDr">

本章全部使用列向量：矩阵每一行产生一个输出通道。L03 采用下列合成矩阵，输出被定义为目标线性 sRGB；这一指定用于生成可比较参考，不构成真实传感器的标定。

<!-- equation-source
$$
M=\begin{bmatrix}
1.10&-0.10&0.00\\
-0.05&1.10&-0.05\\
0.00&-0.10&1.10
\end{bmatrix}\tag{3-7}
$$
-->
<img src="../figures/equations/ch03-3-7.png" width="340" height="88" alt="式（3-7）：M=\begin{bmatrix} 1.10&amp;-0.10&amp;0.00\\ -0.05&amp;1.10&amp;-0.05\\ 0.00&amp;-0.10&amp;1.10 \end{bmatrix}">

矩阵各行和为 1，所以 <!-- inline-equation-source $`(a,a,a)`$ --><img src="../figures/equations/ch03-inline-62948eaa02681414.png" width="57" height="23" alt="(a,a,a)"> 在这项合成变换下仍为 <!-- inline-equation-source $`(a,a,a)`$ --><img src="../figures/equations/ch03-inline-62948eaa02681414.png" width="57" height="23" alt="(a,a,a)">。但“各行和为 1”不能单独证明某个真实相机颜色准确，仍需参考颜色和标定条件。

**算例 3-7：从 WB 到 CCM。** 对 <!-- inline-equation-source $`(387,446,252)/4031`$ --><img src="../figures/equations/ch03-inline-50cfc490c9763ca5.png" width="143" height="23" alt="(387,446,252)/4031">，输出为 <!-- inline-equation-source $`(381.1,458.65,232.6)/4031 \approx (0.094542,0.113781,0.057703)`$ --><img src="../figures/equations/ch03-inline-3d2633fd17571fea.png" width="418" height="23" alt="(381.1,458.65,232.6)/4031 \approx (0.094542,0.113781,0.057703)">。红色由红、绿共同组成；绿色也使用了红、蓝。把矩阵转置或改为行向量乘法会得到另一组结果，必须按契约核对。

### 3.4.3 负值、超范围与颜色判断

带负系数的矩阵可以产生负分量；通道增益也可以把数值推到 1 以上。例如式（3-7）对 <!-- inline-equation-source $`u = (0.05,0.8,0.05)`$ --><img src="../figures/equations/ch03-inline-9ecc44e3af502b71.png" width="139" height="23" alt="u = (0.05,0.8,0.05)"> 得到 <!-- inline-equation-source $`z = (-0.025,0.875,-0.025)`$ --><img src="../figures/equations/ch03-inline-175581035de6f8d3.png" width="194" height="23" alt="z = (-0.025,0.875,-0.025)">。这两个负值来自矩阵组合，与原始 RAW 低于黑电平具有不同原因。中间阶段保留它们，在输出映射处明确处理。

若输入尚未饱和，而 WB 后某通道达到 1.2，这说明该阶段超出了本章归一化输出范围，不能反推传感器已经饱和。如果立刻剪成 1，后续矩阵就无法利用原来的 1.2。提前限制范围是一个真实操作，必须记录位置。

颜色比较保持同一目标空间、编码、裁剪与查看条件。没有参考颜色时，可以记录“某中性候选块的通道比例变化”，却不能由此计算真实照明误差或宣布肤色准确。第 6 章会进一步讨论颜色科学与参数估计。

**课堂练习 E04：固定颜色处理。** 对 <!-- inline-equation-source $`r = (0.4,0.3,0.1)`$ --><img src="../figures/equations/ch03-inline-5d5dd2728945a190.png" width="121" height="23" alt="r = (0.4,0.3,0.1)">，先施加 <!-- inline-equation-source $`D = \mathrm{diag}(1.5,1,2)`$ --><img src="../figures/equations/ch03-inline-13da5a44a74d23d2.png" width="132" height="23" alt="D = \mathrm{diag}(1.5,1,2)">，再施加式（3-7）的 <!-- inline-equation-source $`M`$ --><img src="../figures/equations/ch03-inline-08f271887ce94707.png" width="21" height="19" alt="M">。列出两阶段数值。另对 <!-- inline-equation-source $`u = (0.05,0.8,0.05)`$ --><img src="../figures/equations/ch03-inline-9ecc44e3af502b71.png" width="139" height="23" alt="u = (0.05,0.8,0.05)"> 标出 CCM 后需要在输出阶段处理的分量，并解释其来源。

## 3.5 降噪、锐化、色调和输出编码

### 3.5.1 邻域滤波与细节代价

为理解滤波，先用一维线性信号 <!-- inline-equation-source $`x_i`$ --><img src="../figures/equations/ch03-inline-4f0f1e4a3167d257.png" width="19" height="17" alt="x_i"> 和三点平滑核。令边界规则已固定，有：

<!-- equation-source
$$
(h*x)_i=\frac{x_{i-1}+2x_i+x_{i+1}}{4};\quad h=[1,2,1]/4\tag{3-8}
$$
-->
<img src="../figures/equations/ch03-3-8.png" width="446" height="57" alt="式（3-8）：(h*x)_i=\frac{x_{i-1}+2x_i+x_{i+1}}{4};\quad h=[1,2,1]/4">

核权重之和为 1，因此常量区域保持原值。若三个样本的噪声独立且方差同为 <!-- inline-equation-source $`\sigma^2`$ --><img src="../figures/equations/ch03-inline-914fbbb84366f58b.png" width="21" height="21" alt="\sigma^2">，滤波输出方差是权重平方和乘方差，即 <!-- inline-equation-source $`3\sigma^2/8`$ --><img src="../figures/equations/ch03-inline-207372554be8d744.png" width="45" height="25" alt="3\sigma^2/8">。第 2 章的信号相关噪声、空间相关性或不同位置方差，会使这一简化需要修正。

**算例 3-8：同一滤波的收益与代价。** 在平坦区域，噪声标准差为 4 时，滤波后标准差为 <!-- inline-equation-source $`4\sqrt{3/8} \approx 2.449`$ --><img src="../figures/equations/ch03-inline-3851151b6fc97172.png" width="110" height="27" alt="4\sqrt{3/8} \approx 2.449">。但对阶跃 <!-- inline-equation-source $`[0,0,0,1,1,1]`$ --><img src="../figures/equations/ch03-inline-212ace3082da5fa4.png" width="97" height="23" alt="[0,0,0,1,1,1]">，使用固定镜像边界后得到 <!-- inline-equation-source $`[0,0,0.25,0.75,1,1]`$ --><img src="../figures/equations/ch03-inline-a974077c3a7e2f57.png" width="138" height="23" alt="[0,0,0.25,0.75,1,1]">。波动减小与边缘变软同时发生。只展示平坦区不能证明细节也被保留。

RGB、RAW 或色差域的滤波改变不同对象。对 Bayer 直接使用普通 RGB 邻域核会混合颜色采样，需要先定义对应处理。L03 基线不加入降噪；提高组在注明的线性 RGB 阶段插入一种固定滤波，并保留无滤波基线。

### 3.5.2 反锐化与过冲

反锐化（unsharp masking）增加原信号与平滑结果之间的差异：

<!-- equation-source
$$
y=x+\alpha(x-h*x)\tag{3-9}
$$
-->
<img src="../figures/equations/ch03-3-9.png" width="251" height="38" alt="式（3-9）：y=x+\alpha(x-h*x)">

<!-- inline-equation-source $`\alpha \ge 0`$ --><img src="../figures/equations/ch03-inline-5739c66b58d43664.png" width="44" height="20" alt="\alpha \ge 0"> 为无量纲强度，所有信号在同一数据域。这里的“锐”来自局部对比增加，并不自动说明丢失细节被恢复。

**算例 3-9：更锐也可能出现亮边。** 对算例 3-8 的阶跃，取 <!-- inline-equation-source $`\alpha = 1`$ --><img src="../figures/equations/ch03-inline-b62e17f07daf8575.png" width="44" height="19" alt="\alpha = 1">，得到 <!-- inline-equation-source $`[0,0,-0.25,1.25,1,1]`$ --><img src="../figures/equations/ch03-inline-61663f94892eaecf.png" width="150" height="23" alt="[0,0,-0.25,1.25,1,1]">。过冲出现在边缘两侧。若此后剪到 [0,1]，六个采样恰好回到原阶跃，但中间的过冲证据被隐藏。对带噪纹理或不同输入，裁剪后的效果不一定如此；要同时保存裁剪前范围与最终局部图。

降噪后锐化与锐化后降噪，在不同自适应权重、阈值和裁剪位置下可能不同。研究对照需要写出实际算子，基础课先完成单个滤波和单个反锐化的核对。

### 3.5.3 色调曲线与 sRGB 编码

色调映射规定画面的信号如何进入输出范围；输出传递函数规定目标线性分量如何编码。两者分别记录。在一个限定为 <!-- inline-equation-source $`[0,1]`$ --><img src="../figures/equations/ch03-inline-463f2998327eb3a6.png" width="37" height="23" alt="[0,1]"> 的教学例子中，可用 <!-- inline-equation-source $`T(C) = \sqrt{C}`$ --><img src="../figures/equations/ch03-inline-f57cbc646874abd1.png" width="87" height="26" alt="T(C) = \sqrt{C}"> 提亮中间值，但它是额外的色调曲线，不能称为精确 sRGB 编码。L03 为隔离颜色和相位错误，固定色调为恒等映射 <!-- inline-equation-source $`T(C)=C`$ --><img src="../figures/equations/ch03-inline-f8aa9ac5281a8165.png" width="74" height="23" alt="T(C)=C">。

对经过范围限制的目标线性 sRGB 通道 <!-- inline-equation-source $`C \in [0,1]`$ --><img src="../figures/equations/ch03-inline-f9a641b30e48a5df.png" width="68" height="23" alt="C \in [0,1]">，sRGB 编码采用 [2]：

<!-- equation-source
$$
f(C)=C'=\begin{cases}
12.92\,C, & C\le 0.0031308\\
1.055\,C^{1/2.4}-0.055, & C>0.0031308
\end{cases}\tag{3-10}
$$
-->
<img src="../figures/equations/ch03-3-10.png" width="516" height="63" alt="式（3-10）：f(C)=C&#x27;=\begin{cases} 12.92\,C, &amp; C\le 0.0031308\\ 1.055\,C^{1/2.4}-0.055, &amp; C&gt;0.0031308 \end{cases}">

**算例 3-10：线性 0.18 如何保存。** <!-- inline-equation-source $`C = 0.18`$ --><img src="../figures/equations/ch03-inline-9c341f995b87ecd6.png" width="66" height="20" alt="C = 0.18"> 得 <!-- inline-equation-source $`C′ \approx 0.461356`$ --><img src="../figures/equations/ch03-inline-0314358aeaa185af.png" width="103" height="20" alt="C′ \approx 0.461356">，再采用本章 8 位舍入规则：

<!-- equation-source
$$
q=\lfloor 255C'+0.5\rfloor\tag{3-11}
$$
-->
<img src="../figures/equations/ch03-3-11.png" width="239" height="39" alt="式（3-11）：q=\lfloor 255C&#x27;+0.5\rfloor">

得到 118。若误把 0.18 直接当作编码值保存，则为 46。这个差异来自输出解释，不能归因于曝光改变。若在恒等色调之外先加 <!-- inline-equation-source $`\sqrt{C}`$ --><img src="../figures/equations/ch03-inline-00e8ce193ecd9ada.png" width="30" height="24" alt="\sqrt{C}">，结果也会改变，因为处理操作增加了一项。

范围限制、编码和量化的顺序必须固定。L03 在 CCM 后记录未限制的目标线性 RGB，再施加恒等色调、剪到 [0,1]、执行式（3-10）、执行式（3-11）。矩阵前没有范围限制。8 位线性量化和 8 位编码量化的误差分布不同，研究生在 H08 分析。

### 3.5.4 Y′CbCr 的矩阵、范围和布局

作为独立输出示例，采用 BT.601-6 第 2.5 节的非线性分量与色差构造 [5]。令输入 <!-- inline-equation-source $`R′、G′、B′ \in [0,1]`$ --><img src="../figures/equations/ch03-inline-c05ffc643fc87f05.png" width="121" height="24" alt="R′、G′、B′ \in [0,1]"> 已具有该例的编码与颜色约定：

<!-- equation-source
$$
\begin{aligned}
Y'&=0.299R'+0.587G'+0.114B'\\
C_b&=(B'-Y')/1.772;\quad C_r=(R'-Y')/1.402
\end{aligned}\tag{3-12}
$$
-->
<img src="../figures/equations/ch03-3-12.png" width="470" height="62" alt="式（3-12）：\begin{aligned} Y&#x27;&amp;=0.299R&#x27;+0.587G&#x27;+0.114B&#x27;\\ C_b&amp;=(B&#x27;-Y&#x27;)/1.772;\quad C_r=(R&#x27;-Y&#x27;)/1.402 \end{aligned}">

在这一归一化约定下，<!-- inline-equation-source $`Y′`$ --><img src="../figures/equations/ch03-inline-018882aa4b495ab4.png" width="22" height="18" alt="Y′"> 的标称范围为 <!-- inline-equation-source $`[0,1]`$ --><img src="../figures/equations/ch03-inline-463f2998327eb3a6.png" width="37" height="23" alt="[0,1]">，<!-- inline-equation-source $`C_b、C_r`$ --><img src="../figures/equations/ch03-inline-8ea6b263f8b606a7.png" width="48" height="22" alt="C_b、C_r"> 为 <!-- inline-equation-source $`[-0.5,0.5]`$ --><img src="../figures/equations/ch03-inline-33c4cdfd561a8ffa.png" width="74" height="23" alt="[-0.5,0.5]">。8 位有限范围用：

<!-- equation-source
$$
\begin{aligned}
Y_8&=\lfloor 16+219Y'+0.5\rfloor\\
C_{b,8}&=\lfloor 128+224C_b+0.5\rfloor\\
C_{r,8}&=\lfloor 128+224C_r+0.5\rfloor
\end{aligned}\tag{3-13}
$$
-->
<img src="../figures/equations/ch03-3-13.png" width="317" height="89" alt="式（3-13）：\begin{aligned} Y_8&amp;=\lfloor 16+219Y&#x27;+0.5\rfloor\\ C_{b,8}&amp;=\lfloor 128+224C_b+0.5\rfloor\\ C_{r,8}&amp;=\lfloor 128+224C_r+0.5\rfloor \end{aligned}">

**算例 3-11：一个中性编码值。** 输入 <!-- inline-equation-source $`(0.5,0.5,0.5)`$ --><img src="../figures/equations/ch03-inline-eafb8a802a35a843.png" width="93" height="23" alt="(0.5,0.5,0.5)">，得到 <!-- inline-equation-source $`Y′ = 0.5、C_b = C_r = 0`$ --><img src="../figures/equations/ch03-inline-2544c2db567d68c3.png" width="157" height="22" alt="Y′ = 0.5、C_b = C_r = 0">，有限范围输出为 <!-- inline-equation-source $`(126,128,128)`$ --><img src="../figures/equations/ch03-inline-40b9ff540f3210b7.png" width="103" height="23" alt="(126,128,128)">。本书若另外定义全范围教学映射 <!-- inline-equation-source $`Y_8 = \lfloor 255Y′+0.5\rfloor`$ --><img src="../figures/equations/ch03-inline-96b22f19afdb794a.png" width="137" height="23" alt="Y_8 = \lfloor 255Y′+0.5\rfloor">，同一亮度相关分量得到 128。因此矩阵相同，范围映射不同也能产生数值差异。解码端必须使用匹配约定。

这个例子展示矩阵与范围的作用，不把 L03 的 sRGB 输出自动声明为完整 BT.601 视频信号。转为视频还需匹配目标原色、白点、传递函数与采样规则；不能只换矩阵名称。

4:4:4 保留每个位置的三个分量；常见 4:2:0 在一个 2×2 亮度区域对应较少的色度采样。具体采样相位、降采样滤波和布局另需说明。平面存储、交错存储、行步长和填充关系到字节解释，不能由“4:2:0”唯一确定。详细缓冲与设备输出在第 15、16 章展开。

## 3.6 模块顺序、消融及教学 ISP 与设备 ISP 的关系

### 3.6.1 冻结一条基线

基线使一项变化可归因。固定输入、相位、黑白电平、边界、WB、CCM、色调和输出之后，再只修改一个设置。例如把黑电平从 64 改为 80，其它配置保持相同。比较既看最终暗部，也检查归一化阶段；如果该阶段已经不同，后续偏色是差异传播的结果。

阶段记录最少包括形状、域、范围、负值或超范围比例、选定像素和完整参数。饱和掩码始终来自原 RAW，不由最终 255 的输出值代替。

| 观察 | 候选原因 | 优先检查 | 证据限制 |
|---|---|---|---|
| 暗部整体偏低 | 黑电平过高、重复扣黑、色调不同 | 原始码值与第一个浮点阶段 | 最终变暗不能唯一定位 |
| 红蓝关系变化 | CFA 相位、通道顺序、固定 WB | CFA、去马赛克与 WB 两阶段 | 彩色场景均值不能当作照明真值 |
| 边角变亮且波动上升 | 阴影增益、场景或曝光不同 | 同输入空间增益和校正前后范围 | 需固定采集和显示 |
| 边缘亮线、暗线 | 反锐化过冲、插值或输入结构 | 未裁剪的边缘剖面 | 裁剪可隐藏数值过冲 |
| 输出过暗 | 未编码、重复解码、色调或采集不同 | 输出函数与保存约定 | 截图不能替代线性记录 |

*表 3-3　症状、候选原因与可区分的检查。*

### 3.6.2 单项消融与首次差异

消融在这里指保持其余条件，移除模块或改变一项参数，检查预测是否成立。错误诊断可按图 3-3 组织。

```mermaid
flowchart TD
    A["固定输入与完整基线"] --> B["先写错误设置的预测"]
    B --> C["只改一项并保存各阶段"]
    C --> D["定位首次差异<br/>核对域、相位、单位与范围"]
    D --> E["修正设置并重新运行"]
    E --> F["比较恢复情况与压力案例<br/>说明结论和下一项检查"]
```

*图 3-3　可复查的错误诊断路径。恢复正确参数验证因果链，压力输入检查结论边界。*

**课堂练习 E05：定位错误。** 两个流程使用相同原始 RAW。归一化阶段相同，去马赛克阶段红蓝通道交换，WB 与输出阶段随后不同。列出两个候选原因、第一项检查及恢复测试。再讨论：只看到最终偏蓝，为什么证据更弱？

### 3.6.3 研究生讨论：顺序何时等价

令 <!-- inline-equation-source $`L`$ --><img src="../figures/equations/ch03-inline-72dfcfb0c470ac25.png" width="15" height="19" alt="L"> 为固定相位、固定边界、每个颜色独立执行的线性去马赛克，<!-- inline-equation-source $`D_{\mathrm{RAW}}`$ --><img src="../figures/equations/ch03-inline-554a956b60b46248.png" width="48" height="21" alt="D_{\mathrm{RAW}}"> 按采样颜色乘固定增益，<!-- inline-equation-source $`D_{\mathrm{RGB}}`$ --><img src="../figures/equations/ch03-inline-a9de35834ff2ceaa.png" width="45" height="20" alt="D_{\mathrm{RGB}}"> 对输出三个通道乘相同增益。若两个绿色位置共用增益，且没有裁剪、取整和自适应权重，则：

<!-- equation-source
$$
L(D_{\mathrm{RAW}}x)=D_{\mathrm{RGB}}L(x)\tag{3-14}
$$
-->
<img src="../figures/equations/ch03-3-14.png" width="291" height="38" alt="式（3-14）：L(D_{\mathrm{RAW}}x)=D_{\mathrm{RGB}}L(x)">

理由是每个缺失颜色都为同色样本的加权和：<!-- inline-equation-source $`\sum a_k(g_c x_k)=g_c\sum a_k x_k`$ --><img src="../figures/equations/ch03-inline-3327114afd4a545d.png" width="174" height="23" alt="\sum a_k(g_c x_k)=g_c\sum a_k x_k">。已观测采样也满足该关系。边界延拓必须仍取同色样本。两个绿色增益不同、权重依赖图像或中间量化时，这个证明的条件就不齐全。

**算例 3-12：裁剪打破等价。** 一个待估计红色的两点邻域为 0.4、0.8，红增益为 2。先乘并剪到 [0,1] 再平均，得 <!-- inline-equation-source $`(0.8+1)/2=0.9`$ --><img src="../figures/equations/ch03-inline-57bc4d994754a7c6.png" width="123" height="23" alt="(0.8+1)/2=0.9">；先平均再乘并剪，得 <!-- inline-equation-source $`\mathrm{clip}(0.6\times 2)=1`$ --><img src="../figures/equations/ch03-inline-9d22569f19119299.png" width="119" height="23" alt="\mathrm{clip}(0.6\times 2)=1">。输入、增益相同，差异来自非线性限制的位置。

CCM 与 WB 是另一项顺序问题：<!-- inline-equation-source $`MD`$ --><img src="../figures/equations/ch03-inline-7abcf6dac49247ef.png" width="35" height="19" alt="MD"> 与 <!-- inline-equation-source $`DM`$ --><img src="../figures/equations/ch03-inline-6a3aea19761ac823.png" width="35" height="19" alt="DM"> 一般不相等。用 <!-- inline-equation-source $`r=(0.4,0.3,0.1)`$ --><img src="../figures/equations/ch03-inline-b70b3e95a8d14205.png" width="121" height="23" alt="r=(0.4,0.3,0.1)">、式（3-7）的矩阵与固定增益，得到 <!-- inline-equation-source $`MDr=(0.63,0.29,0.19)`$ --><img src="../figures/equations/ch03-inline-c1bb7c710393c253.png" width="175" height="23" alt="MDr=(0.63,0.29,0.19)">，<!-- inline-equation-source $`DMr=(0.615,0.305,0.16)`$ --><img src="../figures/equations/ch03-inline-c2510cafbecda72d.png" width="191" height="23" alt="DMr=(0.615,0.305,0.16)">。因此“两个操作都是线性的”不能证明可交换。H07、H08 应给具体算子与反例，而不是只写结论。

### 3.6.4 从教学流程进入 Qualcomm 系统

本章的浮点顺序流程服务于解释与核对；设备实现可能融合模块、使用有限精度、并行运行或加入自适应处理。英文底本介绍了前端／后端和 Frame／Node／Graph／Flow 的模块化思想 [1]。我们先保留阶段契约，复杂图引擎与多帧管理在后续章按任务展开。

承接 CH01，Qualcomm 实践先建立离线参考，再按目标平台核对 ISP 角色、应用请求与结果、可访问参数和资源预算。系统入口沿用全书来源清单，不在本章宣称某款设备具有某个内部顺序或性能。第 15—17 章记录目标设备、软件版本与接口；本章实验不用于证明设备功耗、时延或真实颜色准确度。

## 本章小结与理解检查

一个可解释的 ISP 从明确输入开始。扣黑与阴影校正改变已有采样；去马赛克估计缺失颜色；固定 WB 与 CCM 在明确线性域中调整通道；滤波和锐化改变局部结构；色调、范围限制、编码与量化决定输出表示。阶段数据和参数共同支持错误定位，最终图像只是证据的一部分。

学完本章，请不看正文回答：

1. 去马赛克新增哪些估计量，哪些输出来自原采样？
2. 比较两个 RGB 数组前，要固定哪些数据域、颜色和输出约定？
3. 一个错误最早在哪个阶段显现，当前证据能支持什么结论？

## 课后作业

本科完成 H01—H06；研究生完成基础理解检查，并增加 H07—H08。每道诊断或研究题写出可执行验证。

**H01　概念：五种表示。** 为 Bayer RAW、传感器线性 RGB、目标线性 RGB、编码 RGB 与 Y′CbCr 分别写出通道含义及必要约定。解释为何相同数值不保证相同颜色或亮度。

**H02　计算：从 Bayer 到固定 WB。** 使用 L03 部分 A，按 RGGB、黑电平 64、白电平 4095，手算 (2,2) 的双线性线性 RGB，再乘 WB 增益 <!-- inline-equation-source $`(1.5,1,2)`$ --><img src="../figures/equations/ch03-inline-f4711d95ddef1baa.png" width="68" height="23" alt="(1.5,1,2)">。注明坐标、邻域、尺度、已知和估计分量。公式允许使用正文，计算过程独立完成。

**H03　计算：阴影增益与噪声。** 扣黑后的边角信号为 100 DN、噪声标准差为 5 DN，阴影增益为 2。忽略量化和裁剪，计算输出信号、标准差、方差与 SNR。解释变亮能够支持哪些结论。

**H04　概念：操作和参数来源。** 区分固定 WB、AWB、CCM、色调映射和输出编码，各说明输入域、作用及本章参数来源。指出哪些属于估计问题，哪些是执行给定规则。

**H05　诊断：三个症状。** 对错误黑电平、错误 Bayer 相位、过强锐化，分别提出预期症状、一个其它可能原因及一项可区分的阶段检查。说明仅看最终图像的局限。

**H06　设计：单模块对照。** 选择坏点、阴影、降噪或锐化中的一个模块，设计基线与单项改动。固定输入、其余参数、裁剪与显示，写出阶段统计、评价区域、成功判据和一个失败场景。没有运行时，将实验结论写为待测。

**H07　研究：固定 WB 的位置。** 在固定同色线性插值、共用绿色增益、无裁剪和无限精度的条件下，分析 RAW 域 WB 与去马赛克后 WB 的关系。再用含裁剪、取整或自适应权重的具体例子检验差异，注明边界与算子。

**H08　研究：两个量化位置。** 在同一最小 ISP 中比较“传感器线性 RGB 后量化”和“输出编码后量化”。规定 8 位尺度、范围限制、<!-- inline-equation-source $`\lfloor t+0.5\rfloor`$ --><img src="../figures/equations/ch03-inline-7270e39c0186823b.png" width="65" height="23" alt="\lfloor t+0.5\rfloor"> 舍入与必要反变换，以暗部、彩色块和边缘为固定输入，在线性目标域评价误差。分析是否能迁移到另一组传感器参数，不把两种数据域的整数直接相减。

## 实验 L03　最小 ISP 与逐阶段错误诊断

本实验约需 3 小时，使用纸笔检查数组，并在普通计算机上运行合成场景。程序只用 Python 3 标准库，无需相机、SDK、图像库或下载数据。先预测，再运行基线，最后只改一项。参考程序直接给出规则，学生仍需核对采样、解释差异和报告失败情况。

### L03.1 两份确定性教学输入

**部分 A：4×4 数组。** 数据 ID 为 `CH03-L03-A-V1`。12 位已解包整数，RGGB，黑电平 64、白电平 4095，行优先，行列坐标从 1 开始。

| 行＼列 | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| 1 | 320 | 512 | 336 | 520 |
| 2 | 508 | 190 | 516 | 196 |
| 3 | 304 | 504 | 328 | 524 |
| 4 | 500 | 184 | 512 | 190 |

*表 3-4　L03 手算输入；与 CH02-L02-V1 相比仅改动 (3,3) 与 (4,4)，先检查未饱和内点。*

压力对照将 (3,3) 恢复为 4095、(4,4) 恢复为 58，沿用 CH02 的两项特殊采样。前者记录原始饱和，后者记录低于黑电平；仅凭这两个标签不自动列入坏点表。学生重算受影响内点，说明参考插值的局限。

**部分 B：64×64 合成场景。** 数据 ID 为 `CH03-L03-B-V1`。下表使用从 0 开始的坐标及左闭右开范围，定义每个位置的理想传感器线性 RGB <!-- inline-equation-source $`S(y,x)`$ --><img src="../figures/equations/ch03-inline-2ddf56848989b12c.png" width="52" height="23" alt="S(y,x)">。从左上开始 RGGB 采样；像素不是实拍人像，而是用于分别检验暗部、颜色、边缘与高频失败的测试场景。

| 区域 | 坐标条件 | 理想传感器 RGB |
|---|---|---|
| 暗部中性 | y < 24，x < 16 | (0.008,0.012,0.006) |
| 中间调中性 | y < 24，16 ≤ x < 32 | (0.08,0.12,0.06) |
| 彩色块 | y < 24，32 ≤ x < 48 | (0.20,0.06,0.025) |
| 亮彩色块 | y < 24，48 ≤ x < 64 | (0.50,0.15,0.075) |
| 斜边 | 24 ≤ y < 48 | x < y 时 (0.04,0.06,0.03)，否则 (0.4,0.6,0.3) |
| 一像素宽条纹 | y ≥ 48，x < 32 | 偶数列 (0.04,0.06,0.03)，奇数列 (0.4,0.6,0.3) |
| 高增益彩色块 | y ≥ 48，x ≥ 32 | (0.8,0.15,0.05) |

*表 3-5　可重建的场景定义。条纹故意挑战颜色采样假设，高增益块用于区分原始饱和与处理超范围。*

令该位置的采样颜色为 <!-- inline-equation-source $`c(y,x)`$ --><img src="../figures/equations/ch03-inline-60ac7e0f01e78316.png" width="48" height="23" alt="c(y,x)">，构造原始码值：

<!-- equation-source
$$
\begin{aligned}
\delta(y,x)&=((17y+13x)\bmod 5)-2\\
v(y,x)&=\mathrm{clip}_{[0,4095]}\bigl(64+\lfloor 4031\,S_c(y,x)+0.5\rfloor+\delta\bigr)
\end{aligned}\tag{3-15}
$$
-->
<img src="../figures/equations/ch03-3-15.png" width="498" height="67" alt="式（3-15）：\begin{aligned} \delta(y,x)&amp;=((17y+13x)\bmod 5)-2\\ v(y,x)&amp;=\mathrm{clip}_{[0,4095]}\bigl(64+\lfloor 4031\,S_c(y,x)+0.5\rfloor+\delta\bigr) \end{aligned}">

<!-- inline-equation-source $`\delta`$ --><img src="../figures/equations/ch03-inline-d203ba01eef4198c.png" width="12" height="20" alt="\delta"> 是 −2 到 2 DN 的固定周期扰动，**不是泊松—高斯随机样本**。L03 共享 CH02 的黑白电平和归一化尺度，用这个确定性输入检查处理与诊断，不用它估计真实噪声参数。没有随机种子；复现记录应写“确定性坐标公式”。

完整理想 RGB 已知，合成目标参考为 <!-- inline-equation-source $`z_{\mathrm{ref}}(y,x)=MD\,S(y,x)`$ --><img src="../figures/equations/ch03-inline-a88d2754117cff46.png" width="165" height="23" alt="z_{\mathrm{ref}}(y,x)=MD\,S(y,x)">，不经过 Bayer 抽样或插值。它在线性目标域用于绝对误差比较；显示参考再经过与输出完全相同的恒等色调、范围限制、sRGB 编码和舍入。这个参考只代表本实验生成模型，不替代真实照片的真值。

### L03.2 固定流程与运行方式

基线配置为 `b=64、w=4095、phase=RGGB、D=diag(1.5,1,2)`，CCM 为式（3-7）。去马赛克使用表 3-2 和 3.3.3 的镜像边界。中间不裁剪，恒等色调后只在输出处剪到 [0,1]。程序记录原始 DN、归一化 Bayer、去马赛克 RGB、WB、CCM、编码 RGB 与量化输出。

将下面完整代码块保存为 `ch03_l03.py`。在终端依次执行，输出目录应尚不存在：

```bash
python3 ch03_l03.py baseline results/baseline
python3 ch03_l03.py wrong_black results/wrong_black
python3 ch03_l03.py wrong_phase results/wrong_phase
```

本科任选一个错误设置作主要对照；另一个可选。`wrong_black` 只把处理黑电平设为 80，白电平保持 4095；`wrong_phase` 只把处理相位设为 BGGR。生成输入始终是黑电平 64 的 RGGB 数据，参考也保持不变，不能随错误配置重新生成一份“匹配的参考”。

```python
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import sys

SIZE, BLACK, WHITE = 64, 64, 4095
GAINS = (1.5, 1.0, 2.0)
MATRIX = ((1.1, -0.1, 0.0), (-0.05, 1.1, -0.05), (0.0, -0.1, 1.1))
ROIS = {"dark": (4, 20, 4, 12), "neutral": (4, 20, 20, 28),
        "edge": (28, 44, 28, 44), "texture": (52, 60, 4, 28),
        "high_gain": (52, 60, 36, 60)}

def cfa(y, x, phase="RGGB"):
    color = ((0, 1), (1, 2))[y % 2][x % 2]
    return 2 - color if phase == "BGGR" else color

def reflect(i, n):
    while i < 0 or i >= n:
        i = -i if i < 0 else 2 * n - 2 - i
    return i

def demosaic(raw, phase="RGGB"):
    height, width = len(raw), len(raw[0])
    if height < 2 or width < 2:
        raise ValueError("Each axis must have at least two samples")
    axial = ((-1, 0), (1, 0), (0, -1), (0, 1))
    diagonal = ((-1, -1), (-1, 1), (1, -1), (1, 1))
    frame = []
    for y in range(height):
        row = []
        for x in range(width):
            observed = cfa(y, x, phase)
            pixel = []
            for color in range(3):
                if color == observed:
                    value = raw[y][x]
                else:
                    if observed == 1:
                        offsets = ((0, -1), (0, 1)) if cfa(y, x - 1, phase) == color else ((-1, 0), (1, 0))
                    else:
                        offsets = axial if color == 1 else diagonal
                    values = [raw[reflect(y + dy, height)][reflect(x + dx, width)]
                              for dy, dx in offsets]
                    value = sum(values) / len(values)
                pixel.append(value)
            row.append(pixel)
        frame.append(row)
    return frame

def scene(y, x):
    if y < 24:
        return ((0.008, 0.012, 0.006), (0.08, 0.12, 0.06),
                (0.2, 0.06, 0.025), (0.5, 0.15, 0.075))[x // 16]
    if y < 48:
        return (0.04, 0.06, 0.03) if x < y else (0.4, 0.6, 0.3)
    if x < 32:
        return (0.04, 0.06, 0.03) if x % 2 == 0 else (0.4, 0.6, 0.3)
    return (0.8, 0.15, 0.05)

def map_pixels(frame, function):
    return [[function(pixel) for pixel in row] for row in frame]

def wb(pixel):
    return [g * value for g, value in zip(GAINS, pixel)]

def ccm(pixel):
    return [sum(a * v for a, v in zip(row, pixel)) for row in MATRIX]

def srgb(value):
    value = min(1.0, max(0.0, value))
    return 12.92 * value if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055

def quantize(value):
    return min(255, max(0, math.floor(255 * value + 0.5)))

def encode(frame):
    return map_pixels(frame, lambda p: [srgb(v) for v in p])

def as_single_channel(frame):
    return [[[v] for v in row] for row in frame]

def mae(frame, reference, bounds):
    y0, y1, x0, x1 = bounds
    values = [abs(frame[y][x][c] - reference[y][x][c])
              for y in range(y0, y1) for x in range(x0, x1) for c in range(3)]
    return sum(values) / len(values)

def write_frame(path, frame):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["y", "x"] + [f"c{i}" for i in range(len(frame[0][0]))])
        for y, row in enumerate(frame):
            for x, pixel in enumerate(row):
                writer.writerow([y, x] + list(pixel))

def write_ppm(path, encoded_frame):
    with path.open("wb") as f:
        f.write(f"P6\n{len(encoded_frame[0])} {len(encoded_frame)}\n255\n".encode("ascii"))
        f.write(bytes(quantize(v) for row in encoded_frame for p in row for v in p))

def run(mode, out):
    out.mkdir(parents=True, exist_ok=False)
    sensor = [[scene(y, x) for x in range(SIZE)] for y in range(SIZE)]
    raw = [[min(WHITE, max(0, BLACK + math.floor((WHITE - BLACK) * sensor[y][x][cfa(y, x)] + 0.5)
                          + ((17 * y + 13 * x) % 5) - 2))
            for x in range(SIZE)] for y in range(SIZE)]
    black = 80 if mode == "wrong_black" else BLACK
    phase = "BGGR" if mode == "wrong_phase" else "RGGB"
    normalized = [[(v - black) / (WHITE - black) for v in row] for row in raw]
    rgb = demosaic(normalized, phase)
    balanced = map_pixels(rgb, wb)
    target = map_pixels(balanced, ccm)
    reference = map_pixels(sensor, lambda p: ccm(wb(p)))
    encoded = encode(target)
    stages = {"raw_dn": as_single_channel(raw), "normalized": as_single_channel(normalized),
              "demosaic": rgb, "wb": balanced, "ccm": target, "encoded": encoded,
              "quantized": map_pixels(encoded, lambda p: [quantize(v) for v in p])}
    domains = {"raw_dn": "Bayer DN", "normalized": "Bayer normalized",
               "demosaic": "sensor linear RGB", "wb": "WB linear RGB",
               "ccm": "target linear sRGB", "encoded": "sRGB encoded float",
               "quantized": "sRGB encoded 8-bit"}
    digest = hashlib.sha256(json.dumps(raw, separators=(",", ":")).encode("ascii")).hexdigest()
    config = {"data_id": "CH03-L03-B-V1", "code_version": "CH03-L03-REF-V1",
              "python": sys.version, "mode": mode, "input_sha256": digest,
              "true_black": BLACK, "processing_black": black, "white": WHITE,
              "true_phase": "RGGB", "processing_phase": phase,
              "gains": GAINS, "ccm": MATRIX, "tone": "identity",
              "boundary": "reflect without repeating edge", "output": "clip then sRGB then half-up 8-bit",
              "perturbation": "((17*y+13*x)%5)-2 DN; deterministic; no random seed",
              "rois_half_open_y0_y1_x0_x1": ROIS, "domains": domains}
    (out / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    with (out / "stages.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["stage", "domain", "min", "max", "negative_fraction", "over_fraction", "sample_y2_x2"])
        for name, frame in stages.items():
            flat = [v for row in frame for p in row for v in p]
            upper = WHITE if name == "raw_dn" else 255 if name == "quantized" else 1.0
            writer.writerow([name, domains[name], min(flat), max(flat),
                             sum(v < 0 for v in flat) / len(flat),
                             sum(v > upper for v in flat) / len(flat), json.dumps(frame[2][2])])
            write_frame(out / f"{name}.csv", frame)
    saturated = [[[int(v >= WHITE)] for v in row] for row in raw]
    write_frame(out / "sensor_saturated.csv", saturated)
    write_frame(out / "reference_linear.csv", reference)
    write_ppm(out / "output.ppm", encoded)
    write_ppm(out / "reference.ppm", encode(reference))
    with (out / "roi_errors.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["roi", "target_linear_mae"])
        for name, bounds in ROIS.items():
            writer.writerow([name, mae(target, reference, bounds)])
    print(mode, "input_sha256", digest)
    for name, bounds in ROIS.items():
        print(name, "target_linear_mae", format(mae(target, reference, bounds), ".9f"))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("baseline", "wrong_black", "wrong_phase"))
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    run(args.mode, args.out)
```

### L03.3 先预测，再评价

各步骤的建议时间为：契约与预测 20 分钟；手算及运行基线 60 分钟；阶段记录 25 分钟；单项错误消融 35 分钟；评价与报告 40 分钟，共 180 分钟。

1. **契约与预测。** 写明输入、处理参数和阶段域。选择一种错误，在看到结果前预测暗部、颜色或边缘现象，并指定可能最早出现差异的阶段。
2. **手算与基线。** 核对部分 A 的 (2,2)、(2,3) 两个内点；运行部分 B。检查观察通道是否被保留、镜像边界是否保持颜色、配置是否与公式一致。
3. **阶段记录。** 阅读 `stages.csv` 和选定阶段的像素 CSV。程序样本坐标 `(y=2,x=2)` 为从 0 开始，即书面 (3,3)；不能与部分 A 的书面 (2,2) 混用。逐通道值在各阶段 CSV 中可直接复查。
4. **单项消融。** 比较 `config.json`，确认输入哈希相同，生成参数与参考不变，只有一项处理设置不同。寻找第一处阶段差异；恢复基线配置，换一个新目录重跑并核对恢复情况。
5. **评价和失败。** 观察预先定义的五个 ROI，报告目标线性 MAE 与同裁剪显示对照。检查条纹失败与高增益块的处理超范围，再用部分 A 的压力对照解释原始饱和。

目标线性域的平均绝对误差（mean absolute error，MAE）定义为：

<!-- equation-source
$$
\mathrm{MAE}_\Omega=\frac{\sum_{p\in\Omega}\sum_{c=R,G,B}\lvert z_c(p)-z_{\mathrm{ref},c}(p)\rvert}{3\lvert\Omega\rvert}\tag{3-16}
$$
-->
<img src="../figures/equations/ch03-3-16.png" width="432" height="67" alt="式（3-16）：\mathrm{MAE}_\Omega=\frac{\sum_{p\in\Omega}\sum_{c=R,G,B}\lvert z_c(p)-z_{\mathrm{ref},c}(p)\rvert}{3\lvert\Omega\rvert}">

<!-- inline-equation-source $`\Omega`$ --><img src="../figures/equations/ch03-inline-d6aef031749de4a7.png" width="16" height="20" alt="\Omega"> 为相同坐标 ROI，<!-- inline-equation-source $`z`$ --><img src="../figures/equations/ch03-inline-594e519ae499312b.png" width="12" height="15" alt="z"> 与参考都在**未输出裁剪的目标线性域**，尺度由式（3-1）和教学变换定义，无量纲。程序 ROI 采用表 3-6，不因结果好坏临时改变。高增益块的未裁剪线性误差与显示损失分别解释。

| ROI | y 范围 | x 范围 | 主要检查 |
|---|---|---|---|
| dark | [4,20) | [4,12) | 暗部偏置与固定扰动 |
| neutral | [4,20) | [20,28) | 中性块的通道关系 |
| edge | [28,44) | [28,44) | 跨斜边的插值误差 |
| texture | [52,60) | [4,28) | 一像素条纹与颜色采样失效 |
| high_gain | [52,60) | [36,60) | 原始未饱和与输出裁剪的区别 |

*表 3-6　固定 ROI；坐标从 0 开始，区间左闭右开。*

`stages.csv` 的负值／超范围比例按**分量数**统计；RAW 阶段按采样数，RGB 阶段按三个通道的总数。原始饱和掩码单独保存在 `sensor_saturated.csv`。因此一个“比例”也需要说明分母和发生阶段。

PPM 对照以相同查看器、相同缩放、同坐标裁剪显示；输出颜色假设见配置。误差来自给定输入的实际执行，不能用编造的漂亮对照替代运行记录。没有图像查看器时，像素 CSV、ROI 误差与行剖面可以支持数值诊断；若尚未查看图像，应明确这项证据未完成。

### L03.4 提交、分层与评分

提交 2—3 页 Markdown 报告，附保存的参考程序与复现命令、配置、输入哈希、阶段表、ROI 误差、同裁剪对照或明确的数值替代、一个错误及恢复测试、一个失败／压力案例。纸笔路线先完成部分 A 与阶段记录诊断；程序路线完成合成场景的图像比较。

```markdown
# L03 最小 ISP 诊断报告

## 问题与预测
选择哪项错误，预测哪些区域改变，首次差异在哪个阶段。

## 输入与契约
数据 ID、输入哈希、坐标、黑白电平、相位、域与参数来源。

## 基线与单项改动
Python 与代码版本、运行命令、完整配置、手算检查。

## 证据
阶段记录、固定 ROI、线性 MAE、同裁剪对照、恢复测试。

## 失败与限制
条纹、输出裁剪或压力采样；哪些结论仅适用于生成模型。
```

评分为问题与预测 15%、基线与数值正确性 25%、记录与可重复性 20%、消融与评价证据 25%、失败与局限 15%。参数恢复后仍有插值误差，不能把“没有归零”直接视为修正无效；应比较错误恢复与基线自身局限。

本科提高任务任选一项：在平缓区域加入已标注红坏点并用同色邻域替换；给合成 RAW 加一种已知空间衰减，再按式（3-2）校正；在固定线性 RGB 阶段比较无滤波与一种滤波或反锐化。每项提供退化规则、插入阶段和独立对照，保持参考定义一致。

研究生可用顺序或量化实验替换基础重复操作，但仍交共同契约与阶段证据。H08 若在中间施加量化，应把量化值还原到原来的线性尺度再继续流程；若采用输出量化误差，应先按对应传递函数反解到比较域。额外研究投入按项目安排。

## 项目起点：最小 ISP 数据契约与诊断卡

把 CH02 的输入契约扩为一页处理契约：输入阶段、模块顺序、边界、WB 和 CCM 参数来源、各阶段域与范围、色调、输出编码与舍入、原始饱和和处理裁剪的记录，再附一个错误定位实例。

P01 用它建立可解释相机的离线处理主线；P04 用它记录传统基线。CH06 接续参数估计和颜色科学，CH07 接续评价，CH08、CH09 接续明确数据域上的 HDR 与降噪，CH14 接续学习型 ISP。向设备迁移前，还需 CH15—CH17 的目标平台和接口核验。

## 关键术语

| 中文／缩写 | 英文 | 本章含义 |
|---|---|---|
| 图像信号处理／ISP | Image signal processing | 本章可追踪的采样到输出流程 |
| 黑电平校正／BLC | Black level correction | 去除输入偏置并注明处理状态 |
| 坏点校正／DPC | Defective pixel correction | 按缺陷依据替换异常采样 |
| 镜头阴影校正／LSC | Lens shading correction | 逐通道空间增益校正 |
| 去马赛克 | Demosaicing | 估计每个位置缺失的颜色 |
| 传感器线性 RGB | Sensor-linear RGB | 传感器通道下的线性信号表示 |
| 白平衡／WB | White balance | 本章执行给定通道增益 |
| 自动白平衡／AWB | Auto white balance | 根据场景估计参数，CH06 展开 |
| 颜色矩阵／CCM | Color correction matrix | 线性域通道混合与目标变换 |
| 反锐化 | Unsharp masking | 增加信号与平滑结果的差 |
| 输出传递函数 | Output transfer function | 目标线性通道到编码通道的关系 |
| 裁剪、量化 | Clipping, quantization | 范围限制与离散级别表示 |
| 消融 | Ablation | 固定其余条件后改变或移除一项 |
| 平均绝对误差／MAE | Mean absolute error | 在声明域和 ROI 中平均绝对差 |

## 参考与进一步阅读

[1] REN Jianfeng, HAN Junwei. *Mobile Computational Photography: From Sensors to AI-Native Imaging*. 本地英文书稿，第 3 章 *Image Signal Processor ISP*。本章按批准的中文议程重组，模块说明与模拟器架构用于来源对照。

[2] International Color Consortium. *sRGB — Three Component Color Encoding Registry*. 原色、D65 白点与分段传递函数；本章式（3-10）据此核对。另见 ICC 的 *Specification of sRGB*。

[3] MALVAR H S, HE L W, CUTLER R. *High-quality linear interpolation for demosaicing of Bayer-patterned color images*. ICASSP, 2004, pp. 485—488. 论文第 1、2 节用于核对双线性规则、边缘伪影和改进思路；本章未使用其性能数字或实现其 5×5 方法。

[4] Android Open Source Project. *NdkCameraMetadataTags.h*, 固定提交 `a22528a`。颜色校正模式中给出 Bayer 域四通道增益与去马赛克后 3×3 矩阵的约定。本章不实现设备控制，设备支持由平台章核验。

[5] ITU-R. *Recommendation BT.601-6*, 2007, §2.5.1—2.5.3. 非线性分量的亮度／色差构造及有限范围量化。这里明确使用该版作为教学公式来源，不将它称为最新标准。

外部资料的具体地址、读取范围与编辑处理见 [本章来源卡](../editorial/ch03-source-card.md)。课堂与实验参考答案见独立 [教师备课说明](../teacher/ch03-notes.md)。
