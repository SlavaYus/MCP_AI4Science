# Отчёт по обзору литературы

## 1. Graph Neural Network, Link Prediction

### 5 самых цитируемых статей

| # | Название | Год | Цитирований | Авторы |
|---|----------|-----|-------------|--------|
| 1 | Link Prediction Based on Graph Neural Networks | 2018 | 2148 | Muhan Zhang, Yixin Chen |
| 2 | Neural Bellman-Ford Networks: A General Graph Neural Network Framework for Link Prediction | 2021 | 647 | Zhaocheng Zhu et al. |
| 3 | Neo-GNNs: Neighborhood Overlap-aware Graph Neural Networks for Link Prediction | 2022 | 197 | Seongjun Yun et al. |
| 4 | Structure Enhanced Graph Neural Networks for Link Prediction | 2022 | 22 | Baole Ai et al. |
| 5 | Benchmarking Graph Neural Networks on Link Prediction | 2021 | 22 | Xing Wang, Alexander Vinel |

### 5 самых новых статей

| # | Название | Год | Цитирований | Авторы |
|---|----------|-----|-------------|--------|
| 1 | DLS: Dual-Logic Graph Neural Networks with Chaos-Fuzzy Residuals for Robust Link Prediction | 2026 | 0 | Mohammad Mehdi Keikha, Abolfazl Nadi |
| 2 | From Link Prediction to Linear Community Detection: A Finite-Sample Guarantee for Graph Pretraining | 2026 | 0 | Ying Chen et al. |
| 3 | StreamTab: Training-Free Temporal Link Prediction with Tabular Foundation Models | 2026 | 0 | Mingqi Yang, Renqi Wu |
| 4 | Payroll Fraud Detection in Synthetic HR/ERP Graphs: An Inductive Comparison of Rules, Path Features, and Graph Neural Networks | 2026 | н/д | Xiaobo Chen et al. |
| 5 | Bridging Semantics and Structure: A Theoretically Grounded Framework for Link Prediction on TAGs | 2026 | 0 | Chen Shao et al. |

---

## 2. Attention Is All You Need

**Авторы:** Ashish Vaswani, Noam Shazeer, Niki Parmar, Jakob Uszkoreit, Llion Jones, Aidan N. Gomez, Lukasz Kaiser, Illia Polosukhin  
**Год:** 2017  
**arXiv:** https://arxiv.org/abs/1706.03762v7  
**Цитирований:** 128 030  
**Ссылок в статье:** 94

### Абстракт

> The dominant sequence transduction models are based on complex recurrent or convolutional neural networks in an encoder-decoder configuration. The best performing models also connect the encoder and decoder through an attention mechanism. We propose a new simple network architecture, the Transformer, based solely on attention mechanisms, dispensing with recurrence and convolutions entirely. Experiments on two machine translation tasks show these models to be superior in quality while being more parallelizable and requiring significantly less time to train. Our model achieves 28.4 BLEU on the WMT 2014 English-to-German translation task, improving over the existing best results, including ensembles by over 2 BLEU. On the WMT 2014 English-to-French translation task, our model establishes a new single-model state-of-the-art BLEU score of 41.8 after training for 3.5 days on eight GPUs, a small fraction of the training costs of the best models from the literature. We show that the Transformer generalizes well to other tasks by applying it successfully to English constituency parsing both with large and limited training data.

### 5 самых цитируемых работ, цитирующих «Attention Is All You Need»

| # | Название | Год | Цитирований | Авторы |
|---|----------|-----|-------------|--------|
| 1 | BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding | 2019 | 96 362 | Jacob Devlin et al. |
| 2 | Highly accurate protein structure prediction with AlphaFold | 2021 | 51 634 | John Jumper et al. |
| 3 | Swin Transformer: Hierarchical Vision Transformer using Shifted Windows | 2021 | 50 313 | Ze Liu et al. |
| 4 | High-Resolution Image Synthesis with Latent Diffusion Models | 2022 | 38 191 | Robin Rombach et al. |
| 5 | End-to-End Object Detection with Transformers | 2020 | 26 429 | Nicolas Carion et al. |

### 5 самых новых работ, цитируемых «Attention Is All You Need»

| # | Название | Год | Цитирований | Авторы |
|---|----------|-----|-------------|--------|
| 1 | Micro magnetic resonance spectroscopy for noninvasive metabolic screening of mammalian embryos and oocytes | 2025 | 5 | Giulia Sivelli et al. |
| 2 | Solid-state spin coherence time approaching the physical limit | 2025 | 25 | Shuo Han et al. |
| 3 | Single-molecule scale magnetic resonance spectroscopy using quantum diamond sensors | 2024 | 206 | Jiangfeng Du et al. |
| 4 | Establishing a conceptual framework for holistic cell states and state transitions | 2024 | 107 | Susanne M. Rafelski, Julie A. Theriot |
| 5 | The technological landscape and applications of single-cell multi-omics | 2023 | 1 176 | Alev Baysoy et al. |

---

## 3. Первые 600 символов текста статьи

```
Provided proper attribution is provided, Google hereby grants permission to reproduce the tables and figures in this paper solely for use in journalistic or scholarly works. 

 Attention Is All You Need

 Ashish Vaswani * * thanks: Equal contribution. Listing order is random. Jakob proposed replacing RNNs with self-attention and started the effort to evaluate this idea.
Ashish, with Illia, designed and implemented the first Transformer models and has been crucially involved in every aspect of this work. Noam proposed scaled dot-product attention, multi-head attention and the parameter-free pos
```
---

## 4. LightGCN: Simplifying and Powering Graph Convolution Network for Recommendation

**Авторы:** Xiangnan He, Kuan Deng, Xiang Wang, Yan Li, Yongdong Zhang, Meng Wang  
**Год:** 2020  
**arXiv:** https://arxiv.org/abs/2002.02126v4  
**Цитирований:** 7 075  
**Ссылок в статье:** 46  

### Абстракт

> Graph Convolution Network (GCN) has become new state-of-the-art for collaborative filtering. Nevertheless, the reasons of its effectiveness for recommendation are not well understood. Existing work that adapts GCN to recommendation lacks thorough ablation analyses on GCN, which is originally designed for graph classification tasks and equipped with many neural network operations. However, we empirically find that the two most common designs in GCNs -- feature transformation and nonlinear activation -- contribute little to the performance of collaborative filtering. Even worse, including them adds to the difficulty of training and degrades recommendation performance. In this work, we aim to simplify the design of GCN to make it more concise and appropriate for recommendation. We propose a new model named LightGCN, including only the most essential component in GCN -- neighborhood aggregation -- for collaborative filtering. Specifically, LightGCN learns user and item embeddings by linearly propagating them on the user-item interaction graph, and uses the weighted sum of the embeddings learned at all layers as the final embedding. Such simple, linear, and neat model is much easier to implement and train, exhibiting substantial improvements (about 16.0\% relative improvement on average) over Neural Graph Collaborative Filtering (NGCF) -- a state-of-the-art GCN-based recommender model -- under exactly the same experimental setting. Further analyses are provided towards the rationality of the simple LightGCN from both analytical and empirical perspectives.

### 5 самых цитируемых работ, цитирующих LightGCN

| # | Название | Год | Цитирований | Авторы |
|---|----------|-----|-------------|--------|
| 1 | Self-supervised Graph Learning for Recommendation | 2021 | 2 318 | Jiancan Wu, Xiang Wang, Fuli Feng, Xiangnan He et al. |
| 2 | Graph Neural Networks in Recommender Systems: A Survey | 2022 | 2 225 | Shiwen Wu, Fei Sun, Wentao Zhang, X. H. Xie et al. |
| 3 | Bias and Debias in Recommender System: A Survey and Future Directions | 2023 | 1 392 | Jiawei Chen, Hande Dong, Xiang Wang, Fuli Feng et al. |
| 4 | Are Graph Augmentations Necessary? Simple Graph Contrastive Learning for Recommendation | 2022 | 1 345 | Junliang Yu, Hongzhi Yin, Xin Xia, Tong Chen et al. |
| 5 | TALLRec: An Effective and Efficient Tuning Framework to Align Large Language Model with Recommendation | 2023 | 1 196 | Keqin Bao, Jizhi Zhang, Yang Zhang, Wenjie Wang et al. |

### 5 самых новых работ, цитирующих LightGCN

| # | Название | Год | Цитирований | Авторы |
|---|----------|-----|-------------|--------|
| 1 | Transfer Learning vs Graph-Based in Cross-Domain Recommendation Services | 2027 | 0 | Luong Vuong Nguyen, Vy-Rin Nguyen, Nguyen Hoang Anh Vu |
| 2 | EEG-GCN: An EEG-Based Graph Convolution Network for Micro-Video Recommendation | 2027 | 0 | Ming He, Junkai Zhang, Jiashuo Xing |
| 3 | From Nodes to Edges: A Mixture-of-Edge-Experts Framework for Graphs | 2026 | 0 | Zhuonan Zheng, Zhiyao Zhou, Sheng Zhou, Ming Gu et al. |
| 4 | A Review of Recommendation Methods for Item Cold Start | 2026 | 0 | Zhuoyu Qiang |
| 5 | Semantic-enhanced hierarchical graph learning for cognitive diagnosis in intelligent education | 2026 | 0 | Jie Liu, Zheng Guan, Xue Wang, Kaixiang Yan et al. |

### 5 самых цитируемых работ, цитируемых LightGCN

| # | Название | Год | Цитирований | Авторы |
|---|----------|-----|-------------|--------|
| 1 | Deep Residual Learning for Image Recognition | 2016 | 292 876 | Kaiming He, Xiangyu Zhang, Shaoqing Ren, Jian Sun |
| 2 | Adam: A Method for Stochastic Optimization | 2015 | 140 775 | D.P. Kingma, L.J. Ba |
| 3 | Semi-Supervised Classification with Graph Convolutional Networks | 2016 | 46 410 | Thomas Kipf, Max Welling |
| 4 | Understanding the difficulty of training deep feedforward neural networks | 2010 | 24 966 | Xavier Glorot, Yoshua Bengio |
| 5 | Inductive Representation Learning on Large Graphs | 2017 | 24 864 | William L. Hamilton, Rex Ying, Jure Leskovec |

---

## 5. TuckER: Tensor Factorization for Knowledge Graph Completion

**Авторы:** Ivana Balažević, Carl Allen, Timothy M. Hospedales  
**Год:** 2019  
**arXiv:** https://arxiv.org/abs/1901.09590v2  
**Цитирований:** 1 319  
**Ссылок в статье:** 30  

### Абстракт

> Knowledge graphs are structured representations of real world facts. However, they typically contain only a small subset of all possible facts. Link prediction is a task of inferring missing facts based on existing ones. We propose TuckER, a relatively straightforward but powerful linear model based on Tucker decomposition of the binary tensor representation of knowledge graph triples. TuckER outperforms previous state-of-the-art models across standard link prediction datasets, acting as a strong baseline for more elaborate models. We show that TuckER is a fully expressive model, derive sufficient bounds on its embedding dimensionalities and demonstrate that several previously introduced linear models can be viewed as special cases of TuckER.

### 3 самых цитируемых работ, цитирующих TuckER

| # | Название | Год | Цитирований | Авторы |
|---|----------|-----|-------------|--------|
| 1 | A Survey on Knowledge Graphs: Representation, Acquisition, and Applications | 2021 | 4 150 | Shaoxiong Ji, Shirui Pan, Erik Cambria, Pekka Marttinen et al. |
| 2 | Knowledge Graphs | 2021 | 4 077 | Aidan Hogan, Eva Blomqvist, Michael Cochez, Claudia d'Amato et al. |
| 3 | Knowledge Graphs: Opportunities and Challenges | 2023 | 1 032 | Ciyuan Peng, Feng Xia, Mehdi Naseriparsa, Francesco Osborne |

### 3 самых новых работ, цитирующих TuckER

| # | Название | Год | Цитирований | Авторы |
|---|----------|-----|-------------|--------|
| 1 | QGformer: efficient temporal knowledge graph interpolation via query-guided routing and target-side calibration | 2026 | 0 | JiaHao Wang, Jinming Wu, Dongyang Wang, Jun Hu |
| 2 | CHARM: Context-Enhanced and Hardness-Aware Representation Modeling for Knowledge Graph Completion | 2026 | 0 | Hongjun Heng, Chenyang Geng |
| 3 | SIEVE-KGC: Structural evidence-enhanced query encoding for knowledge graph completion | 2026 | 0 | Yonglai Liu, Yanjun Lu |

### 3 самых цитируемых работ, цитируемых TuckER

| # | Название | Год | Цитирований | Авторы |
|---|----------|-----|-------------|--------|
| 1 | Adam: A Method for Stochastic Optimization | 2015 | 138 022 | D.P. Kingma, L.J. Ba |
| 2 | Dropout: a simple way to prevent neural networks from overfitting | 2014 | 51 927 | Nitish Srivastava, Geoffrey E. Hinton, Alex Krizhevsky, Ilya Sutskever et al. |
| 3 | Batch Normalization: Accelerating Deep Network Training by Reducing Internal Covariate Shift | 2015 | 42 619 | Sergey Ioffe, Christian Szegedy |
