---
title: "Source - 06-arxiv-2312.06648-dense-x-retrieval.pdf 2026-12-04 1320"
type: source
tags: [slm, source]
summary: "EMNLP 2024 Main Conference Dense X Retrieval: What Retrieval Granularity Should We Use? Tong Chen♣* Hongwei Wang♢ Sihao Chen♡ Wenhao"
status: current
date: 2026-12-04
sources: []
method: label_clauses
created: "2026-12-04T13:20:55"
---

# Source - 06-arxiv-2312.06648-dense-x-retrieval.pdf 2026-12-04 1320

```text
EMNLP 2024 Main Conference
Dense X Retrieval: What Retrieval Granularity Should We Use?
Tong Chen♣* Hongwei Wang♢ Sihao Chen♡ Wenhao Yu♢
Kaixin Ma♢ Xinran Zhao♠ Hongming Zhang♢ Dong Yu♢
♣University of Washington ♢Tencent AI Lab
♡University of Pennsylvania ♠Carnegie Mellon University
Abstract
Dense retrieval has become a prominent
method to obtain relevant context or world
knowledge in open-domain NLP tasks. When
we use a learned dense retriever on a retrieval
corpus at inference time, an often-overlooked
design choice is the retrieval unit in which the
corpus is indexed, e.g. document, passage, or
sentence. We discover that the retrieval unit
choice significantly impacts the performance of
both retrieval and downstream tasks. Distinct
from the typical approach of using passages or
sentences, we introduce a novel retrieval unit,
proposition, for dense retrieval. Propositions
are defined as atomic expressions within text,
each encapsulating a distinct factoid and presented in a concise, self-contained natural language format. We conduct an empirical comparison of different retrieval granularity. Our
experiments reveal that indexing a corpus by
fine-grained units such as propositions significantly outperforms passage-level units in retrieval tasks. Moreover, constructing prompts
with fine-grained retrieved units for retrievalaugmented language models improves the performance of downstream QA tasks given a specific computation budget.
1 Introduction
Dense retrievers are a popular class of techniques
for accessing external information sources for opendomain NLP tasks (Karpukhin et al., 2020). Before
we use a learned dense retriever to retrieve from a
corpus, an imperative design decision we have to
make is the retrieval unit – i.e. the granularity at
which we segment and index the retrieval corpus
for inference. In practice, the choice of retrieval
units, e.g. documents, fixed-length passage chunks
or sentences, etc, is usually pre-determined based
* Work was done during internship at Tencent AI Lab,
Bellevue.
/github https://github.com/chentong0/
factoid-wiki
Question: What is the angle of the Tower of Pisa?
Passage
Retrieval
Prior to restoration work performed between 1990 and 2001, the tower leaned at
an angle of 5.5 degrees, but the tower now
leans at about 3.99 degrees. This means
the top of the Leaning Tower of Pisa is displaced horizontally 3.9 meters (12 ft 10 in)
from the center.
Sentence
Retrieval
Prior to restoration work performed between 1990 and 2001, the tower leaned at
an angle of 5.5 degrees, but the tower now
leans at about 3.99 degrees.
Proposition
Retrieval
The Leaning Tower of Pisa now leans at
about 3.99 degrees.
Contriever GTR
35
45
55
65
75Recall@5 (%)43.0
65.2
47.3
66.7
52.7
68.0
Passage Retrieval
Contriever GTR
25
30
35
40
45EM@500 (%)
34.1
38.5
36.2
40.1
37.3
41.3
Open-domain QA
Passage Sentence Proposition
Figure 1: (Top) An example of three granularities of
retrieval units of Wikipedia text when using dense retrieval. (Bottom) We observe that retrieving by propositions yields the best retrieval performance in both passage retrieval task and downstream open-domain QA
task, e.g. with Contriever (Izacard et al., 2022) or GTR
(Ni et al., 2022) as the backbone retriever. Highlight indicates the part that contains the answer to the question.
on how the dense retrieval model is instantiated
or trained (Lewis et al., 2020; Lee et al., 2021a;
Santhanam et al., 2022; Ni et al., 2022).
In this paper, we investigate an overlooked research question with dense retrieval inference – at
what retrieval granularity should we segment and
index the retrieval corpus? We aim to investigate
this question in two aspects.
• First, we examine how the granularity of the
index affects passage retrieval performance.
• Second, we investigate whether fine-grained units
1
arXiv:2312.06648v3 [cs.CL] 4 Oct 2024

1. Prior to restoration work performed
between 1990 and 2001, the Leaning Tower
of Pisa leaned at an angle of 5.5 degrees.
2. The Leaning Tower of Pisa now leans at
about 3.99 degrees.
3. The top of the Leaning Tower of Pisa is
displaced horizontally 3.9 meters (12 ft 10 in)
from the center.
Prior to restoration work performed between
1990 and 2001, the tower leaned at an angle of
5.5 degrees , // but the tower now leans at
about 3.99 degrees. // This means the top of the
Learning Tower of Pisa is displaced horizontally
3.9 meters (12 ft 10 in) from the center. WIkipedia
FactoidWiki
?
✓
AnswerQuery
QA Model
Retrieval Units
Retrieval
Units
Passage Retrieval
B C
D
Propositionizer
?
Query
Corpus
Passages
Sentences
Propositions
Retrieval
Units
Retriever
A
Figure 2: We discover that segmenting and indexing a retrieval corpus on the proposition level can be a simple yet
effective strategy to increase dense retrievers’ generalization performance at inference time (A, B). We empirically
compare the retrieval and downstream open-domain QA task performance when dense retrievers work with
Wikipedia indexed at the level of 100-word passages, sentences, or propositions (C, D).
can replace passages in downstream QA tasks.
Based on our empirical experiments, we discover
that selecting the proper retrieval granularity at inference time can be a simple yet effective strategy
for improving dense retrievers’ retrieval and downstream QA performance. We illustrate our intuition
with an example of open-domain QA in Table 1.
The example shows retrieved text by the same retriever at three different granularities. The passage, which represents a coarser retrieval unit with
a longer context, is theoretically able to provide
more relevant information for the question. However, a passage often includes extraneous details
(e.g., restoration period and horizontal displacement in the example of Table 1) that could potentially distract both the retriever and the language
model in downstream tasks (Shi et al., 2023; Yu
et al., 2023b). On the other hand, sentence-level indexing provides a finer-grained approach but does
not entirely address the issue (Akkalyoncu Yilmaz
et al., 2019; Yang et al., 2020). This is because
sentences can still be complex and compounded,
and they are often not self-contained, lacking necessary contextual information (e.g., in the example
of Table 1, “the tower” is the coreference of “Pisa
Tower”) for judging the query-document relevance.
To address these shortcomings of typical retrieval units such as passages or sentences, we propose using proposition as a novel retrieval unit for
dense retrieval. Propositions are defined as atomic
expressions within text, where each encapsulates
a distinct factoid and is presented in a concise,
self-contained natural language format. We show
an example proposition in Table 1. The proposition describes the information regarding the Tower
of Pisa’s current leaning angle in a self-contained
way and precisely responds to what the question
is querying. We provide a more detailed definition
and description of proposition in §2. To validate
the efficacy of using proposition as a retrieval unit
for dense retrievers inference, we first process and
index an English Wikipedia dump with all documents segmented into propositions, which we refer
to as FACTOIDWIKI.
We conduct experiments on five different opendomain QA datasets and empirically compare the
performance of four dual-encoder retrievers when
Wikipedia is indexed by passages, sentences, and
our proposed propositions. Notably, our findings indicate that proposition-based retrieval outperforms
sentence and passage-based retrieval, especially in
terms of generalization, as discussed in §5. This
suggests that propositions, being both compact and
rich in context, enable dense retrievers to access
precise information while maintaining adequate
context. The average improvement over passagebased retrieval of Recall@20 is +10.1 on unsupervised dense retrievers and +2.7 on supervised retrievers, even though these retrievers were directly
trained on passage-level retrieval. Furthermore,
we observe a distinct advantage of propositionbased retrieval in downstream QA performance
when using retrieval-augmented language models,
as elaborated in §6. Retrieval by finer-grained units
inherently provides a higher density of questionrelevant information. This finding implies using
finer-grained units in the prompts achieves the same
performance with a shorter input length, and hence,
a faster inference time.
Our main contributions are:
2

• We provide a systemic study on how retrieval
granularity impacts retrieval and downstream
task performance. We observe that the retrieval
units have a significant impact on performance.
• We introduce FACTOIDWIKI, a processed English Wikipedia dump, where each page is segmented into multiple granularities: passages, sentences, and our proposed propositions.
• We propose retrieval by proposition as an alternative strategy, which achieves better retrieval
and QA accuracy and generalization performance
(with unsupervised retriever), compared to passage or sentence as retrieval unit.
2 Proposition as a Retrieval Unit
The goal of our study is to understand how the granularity of a retrieval corpus influences the dense
retrieval models’ performance empirically. Aside
from commonly-used retrieval units such as 100-
word passages (Karpukhin et al., 2020) or sentences, we propose using proposition as an alternative retrieval unit choice. Here, propositions represent atomic expressions of meanings in text (Min
et al., 2023) with three defining principles below.
1. Each proposition should correspond to a distinct
piece of meaning in text, where the composition
of all propositions would represent the semantics of the entire text.
2. A proposition should be minimal, i.e. it cannot
be further split into separate propositions.
3. A proposition should be contextualized and selfcontained (Choi et al., 2021). A proposition
should include all the necessary context from the
text (e.g. coreference) to interpret its meaning.
The use of proposition as a retrieval unit is inspired by a recent line of work (Min et al., 2023;
Kamoi et al., 2023; Chen et al., 2023a,b), which
finds success in representing and evaluating text
semantics at the level of propositions. We demonstrate the concept of proposition and how a passage
can be split into a set of propositions by an example
on the left side of Figure 2. The passage contains
three propositions, each of which corresponds to
a distinct factoid about the Leaning Tower of Pisa:
the angle before the restoration, the current angle,
and the horizontal displacement.
Within each proposition, necessary context from
the passage is incorporated so that the meaning of
the proposition can be interpreted independently of
# units Avg. # words
Passages 41,393,528 58.5
Sentences 114,219,127 21.0
Propositions 256,885,003 11.2
Table 1: Statistics of text units in the English Wikipedia.
the original text, e.g. the reference of the tower is
resolved into its full mention, the Leaning Tower
of Pisa, in the first proposition. We expect each
proposition to describe exactly one atomic fact, and
so our intuition is that propositions would suitably
work as a retrieval unit for information-seeking
questions.
3 FACTOIDWIKI: Proposition-Level
Index and Retrieval for Wikipedia
We empirically compare passages, sentences, and
propositions as retrieval units on Wikipedia, a
commonly-used retrieval source for knowledgeintensive NLP tasks (Petroni et al., 2021). To allow
a fair comparison across granularities, we process
an English Wikipedia dump from 2021-10-13, as
used by Bohnet et al. (2022). We segment each document text into three different granularities: passages, sentences, and propositions. We include the
details on passage- and sentence-level segmentation of the corpus in Appendix A.
Parsing Passage to Propositions. To segment
the Wikipedia pages into propositions, we finetune
a text generation model, which we refer to as the
Propositionizer. The Propositionizer takes a passage as input and generates the list of propositions
within the passage.
Following Chen et al. (2023b), we train the
Propositionizer with a two-step distillation process.
We first prompt GPT-4 (OpenAI, 2023) with an
instruction containing the proposition definition
and 1-shot demonstration. We include the details
of the prompt in Figure 8. We start with a set of
42k passages and use GPT-4 to generate the seed
set of paragraph-to-proposition pairs. Next, we
use the seed set to finetune a Flan-T5-large model
(Chung et al., 2022). We refer to the processed
corpus as FACTOIDWIKI. The statistics of FAC-
TOIDWIKI are shown in Table 1.
Quality Analysis. We conduct a manual error
analysis to understand the quality of propositions
generated by GPT-4 and the Propositionizer. While
there does not exist a fixed standard on deciding
3

GPT-4 Propositionizer
Not Faithful 0.7% (3/408) 1.3% (6/445)
Not Minimal 2.9% (12/408) 2.0% (9/445)
Not Stand-alone 4.9% (20/408) 3.1% (14/445)
Table 2: Frequency of errors occurred in the generated
propositions. Most generated propositions are faithful,
while a small portion of them are not stand-alone.
a ground truth set of propositions for a passage,
we estimate the frequency of error cases where
(1) a proposition is not fully supported by the passage, (2) a proposition can be further split into
separate propositions, and (3) propositions are not
self-contained, respectively (Table 2). On a random
sample of 50 passages, we observe that almost all
propositions generated by both models are faithful,
while a small portion of the propositions are not
stand-alone.
4 Experimental Settings
To evaluate the impact of the three retrieval unit
choices, we conduct experiments on five different open-domain QA datasets with FACTOIDWIKI.
With each dataset, we evaluate both passage retrieval and downstream QA performance when
dense retrievers work with Wikipedia indexed in
different granularities.
4.1 Open-Domain QA Datasets
We experiment on five different open-domain QA
datasets with Wikipedia as the retrieval source: Natural Questions (NQ, Kwiatkowski et al., 2019),
TriviaQA (TQA, Joshi et al., 2017), Web Questions (WebQ, Berant et al., 2013), SQuAD (Rajpurkar et al., 2016), and Entity Questions (EQ,
Sciavolino et al., 2021).
4.2 Dense Retrieval Models
We compare the performance of the four following
supervised or unsupervised dense retriever models. Here, supervised models refer to ones that
have used human-labeled query-passage pairs as
supervision during training, and vice versa.
• SimCSE (Gao et al., 2021) is a BERT-base (Devlin et al., 2019) encoder trained on unlabeled
sentences sampled randomly from Wikipedia.
SimCSE can be transferred to use as an unsupervised retriever (Chen et al., 2023b).
• Contriever (Izacard et al., 2022) is an unsupervised retriever, instantiated with a BERT-base
encoder. Contriever is contrastively trained by
segment pairs constructed from unlabeled documents from Wikipedia and web crawl data.
• DPR (Karpukhin et al., 2020) is a dual-encoder
BERT-base model fine-tuned on passage retrieval
tasks directly using the question-passage pair labels from NQ, TQA, WebQ and SQuAD.
• GTR (Ni et al., 2022) is a T5-base encoder (Raffel et al., 2020) pretrained on online forum QA
data, and fine-tuned with question-passage pair
labels on MS MARCO (Nguyen et al., 2016) and
NQ datasets.
4.3 Passage Retrieval Evaluation
We evaluate the retrieval performance at the passage level when the corpus is indexed at the passage, sentence, or proposition level respectively.
For sentence and proposition level retrieval, we
follow the setting introduced in Lee et al. (2021b),
where the score of the passage is based on the maximum similarity score between the query and all
sentences or propositions in a passage. In practice,
we first retrieve a slightly larger number of text
units, then map each unit to the source passage,
and eventually return the top-k unique passages.
We use Passage Recall@k as our evaluation metric,
which is defined as the percentage of questions for
which the correct answer is found within the top-k
retrieved passages.
To further understand how different retrieved
passages affect the downstream QA. We use Fusionin-Decoder (FiD, Izacard and Grave, 2021) model
to extract answers from retrieved passages. We use
a T5-large sized FiD model trained on NQ dataset
in our experiments. The exact match (EM) score
computes the percentage of questions for which the
predicted answer exactly matches the ground truth.
4.4 Open-domain QA Evaluation on
Retrieval-Augmented Language Models
Another aspect of the choice of granularity lies
in what units should be used in the prompt for
retrieval-augmented language models. For large
language models, retrieval-augmented generation
is achieved by prepending retrieved units to user instruction and taking them as the input for language
models. We aim to understand the implications of
using retrieved units of different granularity within
the same computational budget at inference time.
To fairly compare using different granularity in the
4

Retriever Granularity NQ TQA WebQ SQuAD EQ Avg. R@5 R@20 R@5 R@20 R@5 R@20 R@5 R@20 R@5 R@20 R@5 R@20
Unsupervised Dense Retrievers
SimCSE Passage 28.8 44.3 44.9 59.4 39.8 56.0 29.5 45.5 28.4 40.3 34.3 49.1
Sentence 35.5 53.1 50.5 64.3 45.3 64.1 37.1 52.3 36.3 50.1 40.9 56.8
Proposition 41.1 58.9 52.4 66.5 50.0 66.8 38.7 53.9 49.5 62.2 46.3 61.7
Contriever Passage 42.5 63.8 58.1 73.7 37.1 60.6 40.8 59.8 36.3 56.3 43.0 62.8
Sentence 46.4 66.8 60.6 75.7 41.7 63.1 45.1 63.5 42.7 61.3 47.3 66.1
Proposition 50.1 70.0 65.1 77.9 45.9 66.8 50.7 67.7 51.7 70.1 52.7 70.5
Supervised Dense Retrievers
DPR Passage 66.0 78.0 71.6 80.2 62.9 74.9 38.3 53.9 47.5 60.4 57.3 69.5
Sentence 66.0 78.0 71.8 80.5 64.1 74.4 40.3 55.9 53.7 66.0 59.2 71.0
Proposition 65.4 77.7 70.7 79.6 62.8 75.1 41.4 57.2 59.4 71.3 59.9 72.2
GTR Passage 66.3 78.4 70.1 79.4 63.3 76.5 54.4 68.1 71.7 80.5 65.2 76.6
Sentence 66.4 79.4 71.6 80.9 62.2 76.8 60.9 73.4 72.5 81.3 66.7 78.4
Proposition 66.5 79.6 72.2 80.9 63.2 77.4 63.3 75.0 74.9 83.0 68.0 79.2
Table 3: Passage retrieval performance (Recall@k = 5, 20) on five different open-domain QA datasets when
pre-trained dense retrievers work with the three different granularity from the retrieval corpus. Underline denotes
cases where the training split of the target dataset was included in the training data of the dense retriever.
prompts under the same computation budget, we
set a token length limit for retrieved units.
For this reason, we follow an evaluation setup
where the maximum number of retrieved tokens
is capped at l = 100 or 500, i.e. only the top
l tokens from passage, sentence, or proposition
level retrieval are fed into the language model as
input. We evaluate the percentage of questions for
which the predicted answer exactly matches (EM)
the ground truth. We denote our metric as EM @
l tokens. We use LLaMA-2-7B (Touvron et al.,
2023) in our evaluation. To ensure the model’s output aligns with the format of each dataset, we employ in-context learning, incorporating four-shot
demonstrations as illustrated in Figure 9.
5 How Does Granularity Influence
Passage Retrieval?
In this section, we report and discuss how indexing the corpus at various granularity influences the
passage retrieval performance. Surprisingly, despite all of the dense retrieval models being trained
on only passage-level documents, all the models
demonstrate on-par or superior performance when
the corpus is indexed at the proposition level. Our
results suggest that indexing the corpus at the finergrained units improves the cross-task generalization on passage retrieval.
5.1 Passage Retrieval Performance
We report our evaluation results in Table 3. We
observe that retrieval by propositions outperforms
retrieval by sentences or passages on most tasks for
both unsupervised and supervised retrievers.
With all dense retrievers tested, propositionlevel retrieval consistently outperforms sentence
and passage-level retrieval on average across the
five datasets. With the unsupervised retrievers, i.e.
SimCSE and Contriever, we see an averaged Recall@5 improvement of +12.0 and +9.3 (35.0%
and 22.5% relative improvement) on five datasets.
With the supervised retrievers, proposition-level
retrieval still shows an advantage on average, yet
the sizes of improvements are smaller. We hypothesize that this is due to these retrievers being trained
on query-passage pairs. For instance, with DPR,
which have been trained on NQ, TQA, WebQ, and
SQuAD, we observe that proposition and sentence
level retrieval perform slightly worse compared to
passage level on three out of the four datasets, with
the exception of SQuAD. As shown in Table 3, all
supervised retrievers demonstrate comparable performance across three levels of retrieval granularity
in NQ, TQA, and WebQ.
However, on datasets that the retriever model has
not seen during training, we observe that retrieval
by proposition demonstrates a clear advantage. For
instance, most notably on SQuAD or EntityQuestions, we observe that proposition-based retrieval
significantly outperforms the other two granularities. We see 25% Recall@5 relative improvement
on EntityQuestions with relatively weak retrievers
like DPR. Furthermore, the Recall@5 of retrieval
by proposition on SQuAD improved most on GTR,
5

101 102 103
Frequency
20
40
60Recall@5
SimCSE
101 102 103
Frequency
20
40
60Recall@5
Contriever
101 102 103
Frequency
40
50
60Recall@5
DPR
101 102 103
Frequency
50
60
70
80Recall@5
GTR
Passage Sentence Proposition
Figure 3: Document retrieval recall vs. the frequency of the target entity in each question from the Entity Questions
dataset. The frequency of each entity (i.e. smaller value ⇒ less common entities, and vice versa) is estimated by
the frequency of the entity in its top-1000 passage retrieved by BM25. On queries with less common entities, we
observe that retrieving by proposition shows a larger advantage over retrieval by proposition.
Retriever Granularity NQ TQA WebQ SQuAD EQ Avg.
top-5 top-20 top-5 top-20 top-5 top-20 top-5 top-20 top-5 top-20 top-5 top-20
Unsupervised Dense Retrievers
SimCSE Passage 16.6 23.6 32.3 40.8 15.5 19.1 14.6 20.7 16.1 20.3 19.0 24.9
Sentence 20.7 28.1 36.0 44.5 18.5 21.9 19.6 25.8 19.9 25.1 23.0 29.1
Proposition 24.5 33.1 37.5 46.2 19.7 23.0 21.4 27.6 26.8 32.0 26.0 32.4
Contriever Passage 23.2 35.1 40.8 50.8 16.3 22.1 23.9 32.7 20.2 27.9 24.9 33.7
Sentence 26.0 36.8 43.4 52.9 18.4 23.9 26.7 34.7 23.7 30.3 27.6 35.7
Proposition 28.9 39.2 47.2 55.6 19.5 25.2 30.8 37.6 28.8 35.8 31.1 38.7
Supervised Dense Retrievers
DPR Passage 41.1 45.6 50.6 57.0 23.7 25.5 18.8 25.4 25.3 29.7 31.9 36.6
Sentence 40.3 45.6 51.7 57.6 24.0 26.9 21.1 27.4 28.6 32.9 33.1 38.1
Proposition 39.7 45.2 51.0 56.8 24.3 27.5 22.2 28.3 32.0 36.0 33.9 38.8
GTR Passage 39.8 46.1 49.7 55.9 23.0 25.9 29.9 35.1 37.8 39.6 36.0 40.5
Sentence 39.4 45.9 51.7 58.0 23.2 26.1 35.7 39.1 38.0 39.9 37.6 41.8
Proposition 40.0 46.9 52.5 58.4 24.2 26.5 37.8 40.4 39.2 41.0 38.7 42.6
Table 4: Open-domain QA performance (Exact Match) using Fusion-in-Decoder model (Izacard and Grave, 2021)
to extract answer from top-5 and top-20 passages retrieved on the index of passages, sentences, and propositions.
with 16% relative improvements.
5.2 Retrieval on Finer-grained Index ⇒
Better Cross-Task Generalization
Our results show the advantage of retrieval on
proposition-level index in cross-task generalization
settings. We observe that on SQuAD and Entity
Questions, retrieval on the proposition-level index
brings more performance gain over the passagelevel index and sentence-level index.
To better understand where the improvements
can be attributed, we conduct an additional analysis
on Entity Questions. As Entity Questions features
questions targeting the properties of longer-tail entities, we study how the retrieval performance under
three different granularities is affected by the occurance of the target entity in question, i.e. whether
the entity appears frequently in Wikipedia or not.
We estimate the frequency of each entity with the
following method. Given the surface form of an entity, we use BM25 to retrieve the top 1000 relevant
passages from Wikipedia. We use the number of
occurrences of the entity in its relevant passages as
an estimate of its frequency. With the 20,000 test
queries, around 25% of the target entities have an
frequency value of less or equal to 3.
Figure 3 shows the passage retrieval performance vs. the frequency of the target entity in
each question. Across all four dense retrievers,
we observe that retrieving by proposition shows a
much larger advantage over retrieving by passages
with questions targeting less common entities. As
the frequency of entities increases, the performance
gap decreases. Our findings indicate that the performance gain from retrieval by proposition can
mostly be attributed to queries for long-tailed information. This echoes our observation that retrieval
on proposition-level index improves the cross-task
generalization performance of dense retrievers.
5.3 Higher Passage Recall ⇒ Higher
Downstream QA Accuracy
To further understand whether the passage retrieval
on a finer-grained index achieves higher down-
6

stream QA performance, we extract the answer
from the retrieved passage by a QA reader, Fusionin-decoder. The results are shown in Table 4.
Retrieval by proposition-level index achieves the
highest average exact match (EM) on all four retriever models. Apart from limited exceptions, the
proposition-level index achieves the highest EM
for most retrieval tasks and on most datasets. We
observe that the trend of downstream QA performance is highly consistent with passage retrieval
recall, suggesting higher passage recall implies better downstream QA performance.
6 How Does Granularity Influence
Retrieval-Augmented LMs?
In this section, we study how the choice of different
granularity used in the prompts affects the retrievalaugmented generation across open-domain QA
tasks. To fairly compare different granularity with
the same computation budget, we limit the number of retrieved tokens for input to the language
model at l = 100 or 500 tokens. Our results suggest that retrieval by finer-grained units enables a
higher density of question-related information in
the prompts, leading to better performance.
6.1 Open-domain QA Performance
Table 5 shows the evaluation results with LLaMA-
2-7B as the language model. Across different retrievers, we observe higher QA performance in
terms of the EM@l metric on average when using
propositions as the retrieval unit.
Using propositions rather than passages in the
prompts, the four dense retrievers—SimCSE, Con-
Retriever, DPR, and GTR—improve by +4.1, +3.2,
+2.7, and +2.8 in the EM@500 score. The improvements for using sentences over passages for the
four retrieval models are +2.4, +2.1, +2, and +1.6,
respectively. It is interesting to note that in the
LLaMA-2-7B model, the QA accuracy on TQA
and WebQ is not sensitive to retrieval type. The
highest improvements over the closed-book setting
are only +4.9 and +3.2, achieved by GTR with
propositions. Nevertheless, we observe that using
sentences and propositions in the prompts results
in higher performance than using passages for all
retrieval models on these two datasets. The results
suggest that using finer-grained units in the prompts
is beneficial to retrieval-augmented generation.
6.2 Finer-grained Granularity ⇒ Higher
Density of Question-Related Information
Intuitively, compared to sentences or passages as
retrieval units, the advantage of propositions is that
the retrieved propositions have a higher density
of relevant information to the query. With finergrained retrieval units, the correct answer to the
query would more likely appear in the top-l retrieved words by a dense retriever.
We illustrate this phenomenon by an analysis
shown in Figure 4. Here, we investigate the position at which the ground truth answer appears in
the top-l retrieved words. Specifically, we calculate the recall of the gold answer within the initial l
retrieved words with GTR working with Wikipedia
indexed in three different granularities.
We show the results in Figure 4 and 7 with l
ranging from 0 to 500 across all five datasets. For
a fixed word retrieval budget, proposition retrieval
shows a higher success rate than sentence and passage retrieval methods. The largest improvement of
proposition retrieval over passage retrieval occurs
within the range of 100-200 words, which corresponds to roughly 10 propositions, 5 sentences, or
2 passages. As word count increases, the recall rate
of the three granularities converges, encompassing
all relevant information.
7 Related Work
Recent works on dense retrievers typically adopt
a dual-encoder architecture (Yih et al., 2011;
Reimers and Gurevych, 2019; Karpukhin et al.,
2020; Ni et al., 2022). With dual-encoders,
each query and document is encoded into a lowdimensional feature vector respectively, and their
relevance is measured by a non-parametric similarity function between the embedding vectors (Mussmann and Ermon, 2016). Due to the limited expressivity from the similarity function, dual encoder
models often generalize poorly to new tasks with
scarce training data (Thakur et al., 2021). Previous
studies use techniques such as data augmentation
(Wang et al., 2022; Yu et al., 2023a; Izacard et al.,
2022; Gao and Callan, 2022; Lin et al., 2023; Dai
et al., 2023), continual pre-training (Chang et al.,
2020; Sachan et al., 2021; Oguz et al., 2022), taskaware training (Xin et al., 2022; Cheng et al., 2023),
hybrid sparse-dense retrieval (Luan et al., 2021;
Chen et al., 2022), or mixed strategy retrieval (Ma
et al., 2022, 2023) and so on to improve cross-task
generalization performance of dense retrievers.
7

Retriever Granularity
NQ TQA WebQ SQuAD EQ Avg.
EM EM EM EM EM EM
@100 @500 @100 @500 @100 @500 @100 @500 @100 @500 @100 @500
Closed-book 23.4 57.4 25.9 13.0 23.2 28.6
Unsupervised Dense Retrievers
SimCSE Passage 20.5 22.9 49.7 52.9 24.5 24.6 13.7 16.6 20.7 25.5 25.8 28.5
Sentence 21.1 24.3 52.1 54.2 24.2 26.1 17.7 21.5 22.9 28.3 27.6 30.9
Proposition 22.0 26.0 51.0 53.9 23.5 27.0 18.6 22.7 25.9 33.6 28.2 32.6
Contriever Passage 24.5 28.7 54.7 57.9 25.7 26.9 17.7 24.2 25.6 32.5 29.6 34.1
Sentence 25.0 30.2 56.3 59.2 26.8 29.2 22.5 28.1 26.1 34.1 31.3 36.2
Proposition 25.8 30.3 56.8 60.0 26.8 29.9 24.8 29.7 27.1 36.5 32.3 37.3
Supervised Dense Retrievers
DPR Passage 30.6 33.7 56.5 60.3 25.0 26.8 14.2 18.9 26.4 31.6 30.6 34.3
Sentence 32.5 34.1 58.3 61.7 25.4 28.0 17.6 22.1 29.8 35.6 32.7 36.3
Proposition 31.5 33.8 57.6 60.6 27.1 28.2 18.2 22.6 32.9 39.7 33.5 37.0
GTR Passage 30.0 33.9 56.9 60.0 24.5 25.9 21.5 27.4 42.2 45.3 35.0 38.5
Sentence 30.9 34.0 58.9 61.9 24.5 27.0 29.8 31.7 42.9 45.9 37.4 40.1
Proposition 32.1 33.8 58.8 62.3 25.7 29.1 32.5 33.1 43.0 48.1 38.4 41.3
Table 5: Open-domain QA performance (EM = Exact Match) with LLaMA-2-7B model (Touvron et al., 2023). The
context in the prompts is constructed by passage, sentence, or propositions limiting at l = 100 or 500 tokens. We
prompt the LLaMA-2-7B model with four-shot demonstrations for each test case.
0 200 400
#Words
50
60
70Recall (%)
GTR / NQ
0 200 400
#Words
60
70Recall (%)
GTR / TQA
0 200 400
#Words
50
60
70Recall (%)
GTR / WebQ
0 200 400
#Words
40
50
60Recall (%)
GTR / SQuAD
0 200 400
#Words
60
70
80Recall (%)
GTR / EQ
Passage Sentence Proposition
Figure 4: Recall of the gold answer in the retrieved text limited to first k words for the GTR retriever. Finer-grained
retrieval has a higher recall across all numbers of words.
The motivation of our work echoes in part with
multi-vector retrieval, e.g. ColBERT (Khattab and
Zaharia, 2020), DensePhrase (Lee et al., 2021a,b),
ME-BERT (Luan et al., 2021), and MVR (Zhang
et al., 2022), where the retrieval model learns to
encode a candidate retrieval unit into multiple vectors to increase model expressivity and improve
retrieval granularity (Seo et al., 2019; Humeau
et al., 2019). Our work instead focuses on the
setting where we do not update the dense retriever
model or its parameters. We show that indexing
the retrieval corpus by different granularity can be
a simple and orthogonal strategy for improving the
generalization of dense retrievers at inference time.
In line with generating retrieval units from the
original corpus, Sarthi et al. (2024) propose using
generative summaries as additional retrieval units
alongside the original text, enhancing queries with
document-level understanding. In contrast, our
work generates propositions to improve queries
related to long-tailed entities. These approaches are
complementary, as they address different aspects
of retrieval enhancement.
The use of propositions as a unit of text representation dates back to the Pyramid method in
summarization evaluation (Nenkova and Passonneau, 2004), where a model-generated summary
is evaluated by each proposition. Proposition extraction from text has been a long-standing task,
with earlier formulations focusing on a structured
representation of propositions (Etzioni et al., 2008;
Gildea and Jurafsky, 2000). More recent studies
have found success in extracting free-text propositions via few-shot prompting with LLMs (Min
et al., 2023; Kamoi et al., 2023), or fine-tuning
compact-sized models (Chen et al., 2023b).
Retrieve-then-read, or more broadly retrieval
augmented generation, has recently emerged as
a popular paradigm for open-domain question answering (Lewis et al., 2021; Jiang et al., 2023; Asai
et al., 2023). While earlier works provide up to
the top 100 retrieved passages for the downstream
8

reader (Izacard and Grave, 2021; Kedia et al.,
2022), the amount of context allowed is significantly reduced when using recent large language
models (Touvron et al., 2023; Yu et al., 2023b), due
to the limited context window length and inability
to reason over long context (Liu et al., 2023). Recent efforts try to improve the quality of the reader
context by filtering or compressing the retrieved
documents (Wang et al., 2023; Xu et al., 2023).
Our work offers a new perspective by changing
the retrieval granularity, in order to achiev greater
information density with a fixed context length.
8 Conclusion
This paper studies how the choice of granularity
for indexing a corpus, as well as the granularity
used in the prompts, influences retrieval and downstream QA performance. Our results show that
retrieval by propositions outperforms passage-level
and sentence-level retrieval on passage retrieval
and downstream QA across five open-domain QA
datasets. Our analysis shows that indexing a corpus
with finer-grained units enhances the cross-task
generalization of dense retrievers and increases
the density of question-related information in the
prompts. We hope that FACTOIDWIKI and our findings will facilitate future research on information
retrieval and retrieval-augmented generation.
Limitations
The scope of our current study on the granularity of retrieval corpus has the following limitations. (1) Retrieval Corpus – Our study only focuses on Wikipedia as the retrieval corpus, due to
the fact that most open-domain QA datasets adopt
Wikipedia as the retrieval corpus. (2) Types of
dense retrievers evaluated – In the current version
of the paper, we evaluate 6 types of popular dense
retrievers, most of which follow the bi- or dualencoder architecture. In future versions, we will
include and discuss results on a broader range of
dense retrievers. (3) Language – Our current study
is limited to English Wikipedia only. We leave the
exploration on other languages to future work.
Ethical Considerations
This article follows the ACL Code of Ethics. Our
work is a foundational research on information
retrieval. To the best of our knowledge, we do
not find obvious risks related to malicious harmful
effects, environmental impact, fairness considerations, or privacy considerations.
Acknowledgements
The authors sincerely appreciate anonymous reviewers for helpful discussions and comments. The
authors would like to thank Xuanyu Ben Zhou,
Ruixin Hong, Ning Dai, and Linfeng Shen for valuable feedback on the project. Xinran Zhao is supported by the ONR Award N000142312840.
```

## Facts
<!-- auto:start -->
- [[When we use … which the corpus is indexed (06-arxiv-2312-06648-20261204-1320 01)]] (unreviewed)
- [[When we use … e.g. document (06-arxiv-2312-06648-20261204-1320 02)]] (unreviewed)
- [[When we use … or sentence. (06-arxiv-2312-06648-20261204-1320 03)]] (unreviewed)
- [[We discover that … and downstream tasks. (06-arxiv-2312-06648-20261204-1320 04)]] (unreviewed)
- [[Distinct from the typical approach of (06-arxiv-2312-06648-20261204-1320 05)]] (unreviewed)
- [[Propositions are defined … each encapsulating a distinct factoid (06-arxiv-2312-06648-20261204-1320 06)]] (unreviewed)
- [[We conduct an empirical comparison of (06-arxiv-2312-06648-20261204-1320 07)]] (unreviewed)
- [[Our experiments reveal that indexing a (06-arxiv-2312-06648-20261204-1320 08)]] (unreviewed)
- [[Moreover, constructing prompts with fine-grained retrieved (06-arxiv-2312-06648-20261204-1320 09)]] (unreviewed)
- [[we segment (06-arxiv-2312-06648-20261204-1320 10)]] (unreviewed)
- [[Before we use … and index the retrieval corpus for (06-arxiv-2312-06648-20261204-1320 11)]] (unreviewed)
- [[Passage Retrieval Prior to restoration work (06-arxiv-2312-06648-20261204-1320 12)]] (unreviewed)
- [[Passage Retrieval Prior … and 2001 (06-arxiv-2312-06648-20261204-1320 13)]] (unreviewed)
- [[the tower leans at an angle (06-arxiv-2312-06648-20261204-1320 14)]] (unreviewed)
- [[the tower now leans at about (06-arxiv-2312-06648-20261204-1320 15)]] (unreviewed)
- [[This means the top of the (06-arxiv-2312-06648-20261204-1320 16)]] (unreviewed)
- [[Sentence Retrieval Prior … and 2001 (06-arxiv-2312-06648-20261204-1320 17)]] (unreviewed)
- [[Sentence Retrieval Prior … the tower leaned at an angle (06-arxiv-2312-06648-20261204-1320 18)]] (unreviewed)
- [[Sentence Retrieval Prior … but the tower now leans at (06-arxiv-2312-06648-20261204-1320 19)]] (unreviewed)
- [[Proposition Retrieval The Leaning Tower of (06-arxiv-2312-06648-20261204-1320 20)]] (unreviewed)
- [[We observe that retrieving by propositions (06-arxiv-2312-06648-20261204-1320 21)]] (unreviewed)
- [[and downstream open-domain QA (06-arxiv-2312-06648-20261204-1320 22)]] (unreviewed)
- [[(Bottom) We observe … 2022) as the backbone retriever. (06-arxiv-2312-06648-20261204-1320 23)]] (unreviewed)
- [[Highlight indicates the … Lee et al. (06-arxiv-2312-06648-20261204-1320 24)]] (unreviewed)
- [[Highlight indicates the … Santhanam et al. (06-arxiv-2312-06648-20261204-1320 25)]] (unreviewed)
- [[Highlight indicates the … Ni et al. (06-arxiv-2312-06648-20261204-1320 26)]] (unreviewed)
- [[Prior to restoration work performed between (06-arxiv-2312-06648-20261204-1320 27)]] (unreviewed)
- [[Prior to restoration … and 2001 (06-arxiv-2312-06648-20261204-1320 28)]] (unreviewed)
- [[Prior to restoration … the Leaning Tower of Pisa leaned (06-arxiv-2312-06648-20261204-1320 29)]] (unreviewed)
- [[The Leaning Tower of Pisa now (06-arxiv-2312-06648-20261204-1320 30)]] (unreviewed)
- [[The top of the Leaning Tower (06-arxiv-2312-06648-20261204-1320 31)]] (unreviewed)
- [[Prior to restoration … and 2001 (06-arxiv-2312-06648-20261204-1320 32)]] (unreviewed)
- [[Prior to restoration … the tower leaned at an angle (06-arxiv-2312-06648-20261204-1320 33)]] (unreviewed)
- [[but the Learning Tower of Pisa (06-arxiv-2312-06648-20261204-1320 34)]] (unreviewed)
- [[and indexing a retrieval corpus on (06-arxiv-2312-06648-20261204-1320 35)]] (unreviewed)
- [[D can replace passages in downstream (06-arxiv-2312-06648-20261204-1320 36)]] (unreviewed)
- [[Based on our empirical experiments (06-arxiv-2312-06648-20261204-1320 37)]] (unreviewed)
- [[improving dense retrievers’ retrieval and downstream (06-arxiv-2312-06648-20261204-1320 38)]] (unreviewed)
- [[The example shows retrieved text by (06-arxiv-2312-06648-20261204-1320 39)]] (unreviewed)
- [[The passage represents a coarser retrieval (06-arxiv-2312-06648-20261204-1320 40)]] (unreviewed)
- [[On the other … Yang et al. (06-arxiv-2312-06648-20261204-1320 41)]] (unreviewed)
- [[sentences can still be complex and (06-arxiv-2312-06648-20261204-1320 42)]] (unreviewed)
- [[This is because … lacking necessary contextual information (e.g. (06-arxiv-2312-06648-20261204-1320 43)]] (unreviewed)
- [[Propositions are atomic expressions within text. (06-arxiv-2312-06648-20261204-1320 44)]] (unreviewed)
- [[Propositions are defined … where each encapsulates a distinct factoid (06-arxiv-2312-06648-20261204-1320 45)]] (unreviewed)
- [[The proposition describes the information regarding (06-arxiv-2312-06648-20261204-1320 46)]] (unreviewed)
- [[To validate the efficacy of using (06-arxiv-2312-06648-20261204-1320 47)]] (unreviewed)
- [[To validate the … and index an English Wikipedia dump (06-arxiv-2312-06648-20261204-1320 48)]] (unreviewed)
- [[we refer to it as FACTOIDWIKI. (06-arxiv-2312-06648-20261204-1320 49)]] (unreviewed)
- [[We conduct experiments on five different (06-arxiv-2312-06648-20261204-1320 50)]] (unreviewed)
- [[We empirically compare the performance of (06-arxiv-2312-06648-20261204-1320 51)]] (unreviewed)
- [[We conduct experiments … and our proposed propositions. (06-arxiv-2312-06648-20261204-1320 52)]] (unreviewed)
- [[This suggests that propositions enable dense (06-arxiv-2312-06648-20261204-1320 53)]] (unreviewed)
- [[The average improvement over passagebased retrieval (06-arxiv-2312-06648-20261204-1320 54)]] (unreviewed)
- [[+2.7 on supervised retrievers (06-arxiv-2312-06648-20261204-1320 55)]] (unreviewed)
- [[Retrieval by finer-grained units inherently provides (06-arxiv-2312-06648-20261204-1320 56)]] (unreviewed)
- [[This finding implies using finer-grained units (06-arxiv-2312-06648-20261204-1320 57)]] (unreviewed)
- [[This finding implies … a faster inference time. (06-arxiv-2312-06648-20261204-1320 58)]] (unreviewed)
- [[We provide a systemic study on (06-arxiv-2312-06648-20261204-1320 59)]] (unreviewed)
- [[We provide a systemic study on (06-arxiv-2312-06648-20261204-1320 60)]] (unreviewed)
- [[We observe that retrieval units have (06-arxiv-2312-06648-20261204-1320 61)]] (unreviewed)
- [[Each page is segmented into multiple (06-arxiv-2312-06648-20261204-1320 62)]] (unreviewed)
- [[We observe that … and our proposed propositions. • We (06-arxiv-2312-06648-20261204-1320 63)]] (unreviewed)
- [[proposition achieves better QA accuracy (06-arxiv-2312-06648-20261204-1320 64)]] (unreviewed)
- [[proposition achieves better retrieval and QA (06-arxiv-2312-06648-20261204-1320 65)]] (unreviewed)
- [[2020 or sentences (06-arxiv-2312-06648-20261204-1320 66)]] (unreviewed)
- [[Each proposition should correspond to a (06-arxiv-2312-06648-20261204-1320 67)]] (unreviewed)
- [[A proposition should be minimal (06-arxiv-2312-06648-20261204-1320 68)]] (unreviewed)
- [[A proposition should be contextualized (06-arxiv-2312-06648-20261204-1320 69)]] (unreviewed)
- [[A proposition should include all the (06-arxiv-2312-06648-20261204-1320 70)]] (unreviewed)
- [[The use of … and evaluating text semantics at the (06-arxiv-2312-06648-20261204-1320 71)]] (unreviewed)
- [[We demonstrate the concept of proposition (06-arxiv-2312-06648-20261204-1320 72)]] (unreviewed)
- [[The passage contains three propositions (06-arxiv-2312-06648-20261204-1320 73)]] (unreviewed)
- [[The passage contains … which corresponds to a distinct factoid (06-arxiv-2312-06648-20261204-1320 74)]] (unreviewed)
- [[The angle is the current angle. (06-arxiv-2312-06648-20261204-1320 75)]] (unreviewed)
- [[The passage contains … and the horizontal displacement. (06-arxiv-2312-06648-20261204-1320 76)]] (unreviewed)
- [[Within each proposition, necessary context from (06-arxiv-2312-06648-20261204-1320 77)]] (unreviewed)
- [[the reference of the tower is (06-arxiv-2312-06648-20261204-1320 78)]] (unreviewed)
- [[We expect each proposition to describe (06-arxiv-2312-06648-20261204-1320 79)]] (unreviewed)
- [[We expect each … and so our intuition is that (06-arxiv-2312-06648-20261204-1320 80)]] (unreviewed)
- [[propositions as retrieval units on Wikipedia (06-arxiv-2312-06648-20261204-1320 81)]] (unreviewed)
- [[To allow a … we process an English Wikipedia dump (06-arxiv-2312-06648-20261204-1320 82)]] (unreviewed)
- [[We segment each document text into (06-arxiv-2312-06648-20261204-1320 83)]] (unreviewed)
- [[passages, sentences, and propositions. (06-arxiv-2312-06648-20261204-1320 84)]] (unreviewed)
- [[The Propositionizer takes a passage as (06-arxiv-2312-06648-20261204-1320 85)]] (unreviewed)
- [[The Propositionizer generates the list of (06-arxiv-2312-06648-20261204-1320 86)]] (unreviewed)
- [[Following Chen et al. (2023b), we (06-arxiv-2312-06648-20261204-1320 87)]] (unreviewed)
- [[We include the details of the (06-arxiv-2312-06648-20261204-1320 88)]] (unreviewed)
- [[We start with a set of (06-arxiv-2312-06648-20261204-1320 89)]] (unreviewed)
- [[The statistics of FAC- TOIDWIKI are (06-arxiv-2312-06648-20261204-1320 90)]] (unreviewed)
- [[We conduct a manual error analysis (06-arxiv-2312-06648-20261204-1320 91)]] (unreviewed)
- [[Most generated propositions … we estimate the frequency of error (06-arxiv-2312-06648-20261204-1320 92)]] (unreviewed)
- [[Most generated propositions … and (3) propositions are not self-contained (06-arxiv-2312-06648-20261204-1320 93)]] (unreviewed)
- [[On a random sample of 50 (06-arxiv-2312-06648-20261204-1320 94)]] (unreviewed)
- [[On a random … while a small portion of the (06-arxiv-2312-06648-20261204-1320 95)]] (unreviewed)
- [[On a random … we conduct experiments on five different (06-arxiv-2312-06648-20261204-1320 96)]] (unreviewed)
- [[With each dataset, we evaluate both (06-arxiv-2312-06648-20261204-1320 97)]] (unreviewed)
- [[With each dataset, … and downstream QA performance when dense (06-arxiv-2312-06648-20261204-1320 98)]] (unreviewed)
- [[With each dataset, … Kwiatkowski et al. (06-arxiv-2312-06648-20261204-1320 99)]] (unreviewed)
- [[TriviaQA (TQA) (06-arxiv-2312-06648-20261204-1320 100)]] (unreviewed)
- [[With each dataset, … Joshi et al. (06-arxiv-2312-06648-20261204-1320 101)]] (unreviewed)
- [[We experiment on Web Questions (WebQ). (06-arxiv-2312-06648-20261204-1320 102)]] (unreviewed)
- [[With each dataset, … Berant et al. (06-arxiv-2312-06648-20261204-1320 103)]] (unreviewed)
- [[SQuAD (Rajpurkar et al., 2016) (06-arxiv-2312-06648-20261204-1320 104)]] (unreviewed)
- [[Entity Questions (EQ, Sciavolino et al., (06-arxiv-2312-06648-20261204-1320 105)]] (unreviewed)
- [[Here, supervised models refer to ones (06-arxiv-2312-06648-20261204-1320 106)]] (unreviewed)
- [[SimCSE (Gao et al., 2021) is (06-arxiv-2312-06648-20261204-1320 107)]] (unreviewed)
- [[Here, supervised models … 2021) is a BERT-base (Devlin et (06-arxiv-2312-06648-20261204-1320 108)]] (unreviewed)
- [[Here, supervised models … 2019) encoder trained on unlabeled sentences (06-arxiv-2312-06648-20261204-1320 109)]] (unreviewed)
- [[Izacard et al. 2022 is an (06-arxiv-2312-06648-20261204-1320 110)]] (unreviewed)
- [[SimCSE can be … instantiated with a BERT-base encoder. (06-arxiv-2312-06648-20261204-1320 111)]] (unreviewed)
- [[Contriever is contrastively trained by segment (06-arxiv-2312-06648-20261204-1320 112)]] (unreviewed)
- [[DPR (Karpukhin et al., 2020) is (06-arxiv-2312-06648-20261204-1320 113)]] (unreviewed)
- [[Contriever is contrastively … 2020) is a dual-encoder BERT-base model (06-arxiv-2312-06648-20261204-1320 114)]] (unreviewed)
- [[Ni et al. 2022 is a (06-arxiv-2312-06648-20261204-1320 115)]] (unreviewed)
- [[DPR (Karpukhin et al., 2020) pretrained (06-arxiv-2312-06648-20261204-1320 116)]] (unreviewed)
- [[GTR fine-tuned with question-passage pair labels (06-arxiv-2312-06648-20261204-1320 117)]] (unreviewed)
- [[passage level respectively. (06-arxiv-2312-06648-20261204-1320 118)]] (unreviewed)
- [[the score of the passage is (06-arxiv-2312-06648-20261204-1320 119)]] (unreviewed)
- [[For sentence and … and all sentences or propositions in (06-arxiv-2312-06648-20261204-1320 120)]] (unreviewed)
- [[In practice, we first retrieve a (06-arxiv-2312-06648-20261204-1320 121)]] (unreviewed)
- [[In practice, we … then map each unit to the (06-arxiv-2312-06648-20261204-1320 122)]] (unreviewed)
- [[In practice, we return the top-k (06-arxiv-2312-06648-20261204-1320 123)]] (unreviewed)
- [[We use Passage Recall@k as our (06-arxiv-2312-06648-20261204-1320 124)]] (unreviewed)
- [[is defined as the percentage of (06-arxiv-2312-06648-20261204-1320 125)]] (unreviewed)
- [[We use Passage Recall@k as our (06-arxiv-2312-06648-20261204-1320 126)]] (unreviewed)
- [[Izacard and Grave 2021) model to (06-arxiv-2312-06648-20261204-1320 127)]] (unreviewed)
- [[The exact match (EM) score computes (06-arxiv-2312-06648-20261204-1320 128)]] (unreviewed)
- [[The exact match … which the predicted answer exactly matches (06-arxiv-2312-06648-20261204-1320 129)]] (unreviewed)
- [[For large language models, retrieval-augmented generation (06-arxiv-2312-06648-20261204-1320 130)]] (unreviewed)
- [[For this reason, we follow an (06-arxiv-2312-06648-20261204-1320 131)]] (unreviewed)
- [[i.e. only the top 100 or (06-arxiv-2312-06648-20261204-1320 132)]] (unreviewed)
- [[proposition level retrieval are fed into (06-arxiv-2312-06648-20261204-1320 133)]] (unreviewed)
- [[We evaluate the percentage of questions (06-arxiv-2312-06648-20261204-1320 134)]] (unreviewed)
- [[We use LLaMA-2-7B (Touvron et al., (06-arxiv-2312-06648-20261204-1320 135)]] (unreviewed)
- [[2023 in our evaluation. (06-arxiv-2312-06648-20261204-1320 136)]] (unreviewed)
- [[To ensure the model’s output aligns (06-arxiv-2312-06648-20261204-1320 137)]] (unreviewed)
- [[To ensure the … we employ in-context learning (06-arxiv-2312-06648-20261204-1320 138)]] (unreviewed)
- [[In this section, … and discuss how indexing the corpus (06-arxiv-2312-06648-20261204-1320 139)]] (unreviewed)
- [[Surprisingly, despite all … all the models demonstrate on-par or (06-arxiv-2312-06648-20261204-1320 140)]] (unreviewed)
- [[retrieval by propositions outperforms retrieval by (06-arxiv-2312-06648-20261204-1320 141)]] (unreviewed)
- [[With the unsupervised … and Contriever (06-arxiv-2312-06648-20261204-1320 142)]] (unreviewed)
- [[With the unsupervised … we see an averaged Recall@5 improvement (06-arxiv-2312-06648-20261204-1320 143)]] (unreviewed)
- [[SimCSE and Contriever see a 22.5% (06-arxiv-2312-06648-20261204-1320 144)]] (unreviewed)
- [[DPR have been trained on NQ. (06-arxiv-2312-06648-20261204-1320 145)]] (unreviewed)
- [[proposition and sentence level retrieval perform (06-arxiv-2312-06648-20261204-1320 146)]] (unreviewed)
- [[For instance, with … with the exception of SQuAD. (06-arxiv-2312-06648-20261204-1320 147)]] (unreviewed)
- [[As shown in Table 3, all (06-arxiv-2312-06648-20261204-1320 148)]] (unreviewed)
- [[all supervised retrievers demonstrate comparable performance (06-arxiv-2312-06648-20261204-1320 149)]] (unreviewed)
- [[However, on datasets that the retriever (06-arxiv-2312-06648-20261204-1320 150)]] (unreviewed)
- [[For instance, most … we observe that proposition-based retrieval significantly (06-arxiv-2312-06648-20261204-1320 151)]] (unreviewed)
- [[We see 25% Recall@5 relative improvement (06-arxiv-2312-06648-20261204-1320 152)]] (unreviewed)
- [[the Recall@5 of retrieval by proposition (06-arxiv-2312-06648-20261204-1320 153)]] (unreviewed)
- [[The frequency of each entity (i.e. (06-arxiv-2312-06648-20261204-1320 154)]] (unreviewed)
- [[and vice versa is estimated by (06-arxiv-2312-06648-20261204-1320 155)]] (unreviewed)
- [[On queries with less common entities, (06-arxiv-2312-06648-20261204-1320 156)]] (unreviewed)
- [[As Entity Questions … we study how the retrieval performance (06-arxiv-2312-06648-20261204-1320 157)]] (unreviewed)
- [[As Entity Questions … i.e. whether the entity appears frequently (06-arxiv-2312-06648-20261204-1320 158)]] (unreviewed)
- [[Given the surface form of an (06-arxiv-2312-06648-20261204-1320 159)]] (unreviewed)
- [[Given the surface … we use BM25 to retrieve the (06-arxiv-2312-06648-20261204-1320 160)]] (unreviewed)
- [[We use the number of occurrences (06-arxiv-2312-06648-20261204-1320 161)]] (unreviewed)
- [[With the 20,000 test queries, around (06-arxiv-2312-06648-20261204-1320 162)]] (unreviewed)
- [[Figure 3 shows the passage retrieval (06-arxiv-2312-06648-20261204-1320 163)]] (unreviewed)
- [[Across all four dense retrievers, we (06-arxiv-2312-06648-20261204-1320 164)]] (unreviewed)
- [[As the frequency of entities increases, (06-arxiv-2312-06648-20261204-1320 165)]] (unreviewed)
- [[Our findings indicate that the performance (06-arxiv-2312-06648-20261204-1320 166)]] (unreviewed)
- [[stream QA performance (06-arxiv-2312-06648-20261204-1320 167)]] (unreviewed)
- [[The results are shown in Table (06-arxiv-2312-06648-20261204-1320 168)]] (unreviewed)
- [[Retrieval by proposition-level index achieves the (06-arxiv-2312-06648-20261204-1320 169)]] (unreviewed)
- [[We observe that the trend of (06-arxiv-2312-06648-20261204-1320 170)]] (unreviewed)
- [[We observe that … suggesting higher passage recall implies better (06-arxiv-2312-06648-20261204-1320 171)]] (unreviewed)
- [[To fairly compare different granularity with (06-arxiv-2312-06648-20261204-1320 172)]] (unreviewed)
- [[To fairly compare … we limit the number of retrieved (06-arxiv-2312-06648-20261204-1320 173)]] (unreviewed)
- [[Our results suggest higher density of (06-arxiv-2312-06648-20261204-1320 174)]] (unreviewed)
- [[Across different retrievers, … we observe higher QA performance in (06-arxiv-2312-06648-20261204-1320 175)]] (unreviewed)
- [[Using propositions rather … and GTR—improve by +4.1 (06-arxiv-2312-06648-20261204-1320 176)]] (unreviewed)
- [[Using propositions rather … and +2.8 in the EM@500 score. (06-arxiv-2312-06648-20261204-1320 177)]] (unreviewed)
- [[The improvements for using sentences over (06-arxiv-2312-06648-20261204-1320 178)]] (unreviewed)
- [[+1.6 (06-arxiv-2312-06648-20261204-1320 179)]] (unreviewed)
- [[the QA accuracy on TQA is (06-arxiv-2312-06648-20261204-1320 180)]] (unreviewed)
- [[The highest improvements over the closed-book (06-arxiv-2312-06648-20261204-1320 181)]] (unreviewed)
- [[+3.2 (06-arxiv-2312-06648-20261204-1320 182)]] (unreviewed)
- [[The results suggest that using finer-grained (06-arxiv-2312-06648-20261204-1320 183)]] (unreviewed)
- [[The results suggest … compared to sentences or passages as (06-arxiv-2312-06648-20261204-1320 184)]] (unreviewed)
- [[the advantage of propositions is that (06-arxiv-2312-06648-20261204-1320 185)]] (unreviewed)
- [[With finergrained retrieval units, the correct (06-arxiv-2312-06648-20261204-1320 186)]] (unreviewed)
- [[We show the results in Figure (06-arxiv-2312-06648-20261204-1320 187)]] (unreviewed)
- [[We show the results in Figure (06-arxiv-2312-06648-20261204-1320 188)]] (unreviewed)
- [[The largest improvement of proposition retrieval (06-arxiv-2312-06648-20261204-1320 189)]] (unreviewed)
- [[The largest improvement … which corresponds to roughly 10 propositions (06-arxiv-2312-06648-20261204-1320 190)]] (unreviewed)
- [[The largest improvement … 5 sentences (06-arxiv-2312-06648-20261204-1320 191)]] (unreviewed)
- [[The largest improvement … or 2 passages. (06-arxiv-2312-06648-20261204-1320 192)]] (unreviewed)
- [[the recall rate of the three (06-arxiv-2312-06648-20261204-1320 193)]] (unreviewed)
- [[As word count … encompassing all relevant information. 7 Related (06-arxiv-2312-06648-20261204-1320 194)]] (unreviewed)
- [[With dual-encoders, each query is encoded (06-arxiv-2312-06648-20261204-1320 195)]] (unreviewed)
- [[each query and document is encoded (06-arxiv-2312-06648-20261204-1320 196)]] (unreviewed)
- [[With dual-encoders, each … and their relevance is measured by (06-arxiv-2312-06648-20261204-1320 197)]] (unreviewed)
- [[Due to the limited expressivity from (06-arxiv-2312-06648-20261204-1320 198)]] (unreviewed)
- [[dual encoder models generalize poorly to (06-arxiv-2312-06648-20261204-1320 199)]] (unreviewed)
- [[Previous studies use techniques such as (06-arxiv-2312-06648-20261204-1320 200)]] (unreviewed)
- [[Previous studies use … Yu et al. (06-arxiv-2312-06648-20261204-1320 201)]] (unreviewed)
- [[Previous studies use … Izacard et al. (06-arxiv-2312-06648-20261204-1320 202)]] (unreviewed)
- [[Previous studies use … Lin et al. (06-arxiv-2312-06648-20261204-1320 203)]] (unreviewed)
- [[continual pre-training Chang et al. (06-arxiv-2312-06648-20261204-1320 204)]] (unreviewed)
- [[Previous studies use … Oguz et al. (06-arxiv-2312-06648-20261204-1320 205)]] (unreviewed)
- [[taskaware training (Xin et al.) (06-arxiv-2312-06648-20261204-1320 206)]] (unreviewed)
- [[hybrid sparse-dense retrieval (Luan et al., (06-arxiv-2312-06648-20261204-1320 207)]] (unreviewed)
- [[Finer-grained retrieval has a higher recall (06-arxiv-2312-06648-20261204-1320 208)]] (unreviewed)
- [[ME-BERT (Luan et al.) (06-arxiv-2312-06648-20261204-1320 209)]] (unreviewed)
- [[The retrieval model learns to encode (06-arxiv-2312-06648-20261204-1320 210)]] (unreviewed)
- [[Our work instead focuses on the (06-arxiv-2312-06648-20261204-1320 211)]] (unreviewed)
- [[We show that indexing the retrieval (06-arxiv-2312-06648-20261204-1320 212)]] (unreviewed)
- [[indexing the retrieval corpus is an (06-arxiv-2312-06648-20261204-1320 213)]] (unreviewed)
- [[The use of … where a model-generated summary is evaluated (06-arxiv-2312-06648-20261204-1320 214)]] (unreviewed)
- [[Proposition extraction from text has been (06-arxiv-2312-06648-20261204-1320 215)]] (unreviewed)
- [[More recent studies … Kamoi et al. (06-arxiv-2312-06648-20261204-1320 216)]] (unreviewed)
- [[reader (Izacard and … Kedia et al. (06-arxiv-2312-06648-20261204-1320 217)]] (unreviewed)
- [[reader (Izacard and … Yu et al. (06-arxiv-2312-06648-20261204-1320 218)]] (unreviewed)
- [[reader (Izacard and … due to the limited context window (06-arxiv-2312-06648-20261204-1320 219)]] (unreviewed)
- [[and inability to reason over long (06-arxiv-2312-06648-20261204-1320 220)]] (unreviewed)
- [[Our work offers a new perspective (06-arxiv-2312-06648-20261204-1320 221)]] (unreviewed)
- [[Our work offers … as well as the granularity used (06-arxiv-2312-06648-20261204-1320 222)]] (unreviewed)
- [[Our work offers … influences retrieval (06-arxiv-2312-06648-20261204-1320 223)]] (unreviewed)
- [[Our work offers … and downstream QA performance. (06-arxiv-2312-06648-20261204-1320 224)]] (unreviewed)
- [[retrieval by propositions outperforms passage-level (06-arxiv-2312-06648-20261204-1320 225)]] (unreviewed)
- [[sentence-level retrieval on passage retrieval (06-arxiv-2312-06648-20261204-1320 226)]] (unreviewed)
- [[retrieval by propositions outperforms passage-level and (06-arxiv-2312-06648-20261204-1320 227)]] (unreviewed)
- [[indexing a corpus with finer-grained units (06-arxiv-2312-06648-20261204-1320 228)]] (unreviewed)
- [[Our analysis shows … and increases the density of question-related (06-arxiv-2312-06648-20261204-1320 229)]] (unreviewed)
- [[(1) Retrieval Corpus – Our study (06-arxiv-2312-06648-20261204-1320 230)]] (unreviewed)
- [[(1) Retrieval Corpus … due to the fact that most (06-arxiv-2312-06648-20261204-1320 231)]] (unreviewed)
- [[(2) Types of … we evaluate 6 types of popular (06-arxiv-2312-06648-20261204-1320 232)]] (unreviewed)
- [[6 types of popular dense retrievers (06-arxiv-2312-06648-20261204-1320 233)]] (unreviewed)
- [[(3) Language – Our current study (06-arxiv-2312-06648-20261204-1320 234)]] (unreviewed)
- [[Our work is a foundational research (06-arxiv-2312-06648-20261204-1320 235)]] (unreviewed)
- [[Xuanyu Ben Zhou, Ruixin Hong, Ning (06-arxiv-2312-06648-20261204-1320 236)]] (unreviewed)
- [[Xinran Zhao is supported by the (06-arxiv-2312-06648-20261204-1320 237)]] (unreviewed)
<!-- auto:end -->

## Not kept
- EMNLP 2024 Main Conference
Dense X Retrieval: What Retrieval Granularity Should We Use? (not_a_claim)
- Tong Chen♣* Hongwei Wang♢ Sihao Chen♡ Wenhao Yu♢
Kaixin Ma♢ Xinran Zhao♠ Hongming Zhang♢ Dong Yu♢
♣University of Washington ♢Tencent AI Lab
♡University of Pennsylvania ♠Carnegie Mellon University
Abstract
Dense retrieval has become a prominent
method to obtain relevant context or world
knowledge in open-domain NLP tasks. (not_a_claim)
- When
we use a learned dense retriever on a retrieval
corpus at inference time (opinion_or_hedge)
- an often-overlooked
design choice is the retrieval unit in (opinion_or_hedge)
- We discover that the retrieval unit
choice significantly impacts the performance of
both retrieval (opinion_or_hedge)
- we introduce a novel retrieval unit (opinion_or_hedge)
- for dense retrieval. (opinion_or_hedge)
- Propositions
are defined as atomic expressions within text (not_a_claim)
- and presented in a concise (opinion_or_hedge)
- self-contained natural language format. (opinion_or_hedge)
- Before
we use a learned dense retriever to retrieve from a
corpus (opinion_or_hedge)
- an imperative design decision we have to
make is the retrieval unit – i.e. the granularity at (opinion_or_hedge)
- In practice, the choice of retrieval
units (not_a_claim)
- e.g. documents (not_a_claim)
- fixed-length passage chunks
or sentences (not_a_claim)
- is usually pre-determined based
* Work was done during internship at Tencent AI Lab (opinion_or_hedge)
- Bellevue.
/github https://github.com/chentong0/
factoid-wiki
Question: What is the angle of the Tower of Pisa? (not_a_claim)
- Sentence
Retrieval
Prior to restoration work performed between 1990 (not_a_claim)
- Contriever GTR
35
45
55
65
75Recall@5 (%)43.0
65.2
47.3
66.7
52.7
68.0
Passage Retrieval
Contriever GTR
25
30
35
40
45EM@500 (%)
34.1
38.5
36.2
40.1
37.3
41.3
Open-domain QA
Passage Sentence Proposition
Figure 1: (Top) An example of three granularities of
retrieval units of Wikipedia text when using dense retrieval. (not_a_claim)
- e.g. with Contriever (Izacard et al. (opinion_or_hedge)
- 2022) or GTR
(Ni et al. (opinion_or_hedge)
- Highlight indicates the part that contains the answer to the question.
on how the dense retrieval model is instantiated
or trained (Lewis et al. (not_a_claim)
- In this paper, we investigate an overlooked research question with dense retrieval inference – at
what retrieval granularity should we segment (opinion_or_hedge)
- and
index the retrieval corpus? (opinion_or_hedge)
- We aim to investigate
this question in two aspects.
• First (opinion_or_hedge)
- we examine how the granularity of the
index affects passage retrieval performance.
• Second (opinion_or_hedge)
- we investigate whether fine-grained units
1
arXiv:2312.06648v3 [cs.CL] 4 Oct 2024 (not_a_claim)
- Prior to restoration work performed between
1990 (not_a_claim)
- WIkipedia
FactoidWiki
?
✓
AnswerQuery
QA Model
Retrieval Units
Retrieval
Units
Passage Retrieval
B C
D
Propositionizer
? (not_a_claim)
- Query
Corpus
Passages
Sentences
Propositions
Retrieval
Units
Retriever
A
Figure 2: We discover that segmenting (not_a_claim)
- We empirically
compare the retrieval (opinion_or_hedge)
- and downstream open-domain QA task performance when dense retrievers work with
Wikipedia indexed at the level of 100-word passages (opinion_or_hedge)
- or propositions (C (not_a_claim)
- we discover
that selecting the proper retrieval granularity at inference time can be a simple yet effective strategy
for improving dense retrievers’ retrieval (opinion_or_hedge)
- We illustrate our intuition
with an example of open-domain QA in Table 1. (not_a_claim)
- The passage (not_a_claim)
- is theoretically able to provide
more relevant information for the question. (opinion_or_hedge)
- However, a passage often includes extraneous details
(e.g. (opinion_or_hedge)
- restoration period (not_a_claim)
- and horizontal displacement in the example of Table 1) that could potentially distract both the retriever (opinion_or_hedge)
- and the language
model in downstream tasks (Shi et al. (opinion_or_hedge)
- Yu
et al. (not_a_claim)
- On the other hand, sentence-level indexing provides a finer-grained approach (opinion_or_hedge)
- but does
not entirely address the issue (Akkalyoncu Yilmaz
et al. (opinion_or_hedge)
- This is (not_a_claim)
- because
sentences can still be complex (not_a_claim)
- and they are often not self-contained (opinion_or_hedge)
- in the example
of Table 1 (not_a_claim)
- “the tower” is the coreference of “Pisa
Tower”) for judging the query-document relevance. (opinion_or_hedge)
- To address these shortcomings of typical retrieval units such as passages or sentences (opinion_or_hedge)
- we propose using proposition as a novel retrieval unit for
dense retrieval. (opinion_or_hedge)
- and is presented in a concise (opinion_or_hedge)
- self-contained natural language format. (opinion_or_hedge)
- We show
an example proposition in Table 1. (not_a_claim)
- and precisely responds to what the question
is querying. (opinion_or_hedge)
- We provide a more detailed definition (not_a_claim)
- and description of proposition in §2. (opinion_or_hedge)
- we first process (not_a_claim)
- Notably, our findings indicate that proposition-based retrieval outperforms
sentence (opinion_or_hedge)
- and passage-based retrieval (opinion_or_hedge)
- especially in
terms of generalization (opinion_or_hedge)
- as discussed in §5. (not_a_claim)
- This
suggests that propositions (opinion_or_hedge)
- being both compact (opinion_or_hedge)
- and
rich in context (opinion_or_hedge)
- while maintaining adequate
context. (opinion_or_hedge)
- though these retrievers were directly
trained on passage-level retrieval. (opinion_or_hedge)
- Furthermore,
we observe a distinct advantage of propositionbased retrieval in downstream QA performance
when using retrieval-augmented language models (not_a_claim)
- as elaborated in §6. (opinion_or_hedge)
- and hence (not_a_claim)
- Our main contributions are:
2 (not_a_claim)
- which achieves better retrieval (opinion_or_hedge)
- compared to passage or sentence as retrieval unit.
2 Proposition as a Retrieval Unit
The goal of our study is to understand how the granularity of a retrieval corpus influences the dense
retrieval models’ performance empirically. (opinion_or_hedge)
- Aside
from commonly-used retrieval units such as 100-
word passages (Karpukhin et al. (not_a_claim)
- we propose using proposition as an alternative retrieval unit choice. (opinion_or_hedge)
- Here, propositions represent atomic expressions of meanings in text (Min
et al. (not_a_claim)
- 2023) with three defining principles below.
1. (opinion_or_hedge)
- where the composition
of all propositions would represent the semantics of the entire text.
2. (opinion_or_hedge)
- i.e. it cannot
be further split into separate propositions.
3. (opinion_or_hedge)
- and selfcontained (Choi et al. (opinion_or_hedge)
- The use of proposition as a retrieval unit is inspired by a recent line of work (Min et al. (opinion_or_hedge)
- Kamoi et al. (not_a_claim)
- Chen et al. (not_a_claim)
- which
finds success in representing (opinion_or_hedge)
- and how a passage
can be split into a set of propositions by an example
on the left side of Figure 2. (opinion_or_hedge)
- each of (not_a_claim)
- in the first proposition. (not_a_claim)
- and Retrieval for Wikipedia
We empirically compare passages (not_a_claim)
- a
commonly-used retrieval source for knowledgeintensive NLP tasks (Petroni et al. (opinion_or_hedge)
- To allow
a fair comparison across granularities (opinion_or_hedge)
- as
used by Bohnet et al. (2022). (opinion_or_hedge)
- We include the
details on passage- (not_a_claim)
- and sentence-level segmentation of the corpus in Appendix A.
Parsing Passage to Propositions. (opinion_or_hedge)
- To segment
the Wikipedia pages into propositions (opinion_or_hedge)
- we finetune
a text generation model (opinion_or_hedge)
- which we refer to as the
Propositionizer. (opinion_or_hedge)
- We first prompt GPT-4 (OpenAI (not_a_claim)
- 2023) with an
instruction containing the proposition definition (not_a_claim)
- and 1-shot demonstration. (opinion_or_hedge)
- and use GPT-4 to generate the seed
set of paragraph-to-proposition pairs. (opinion_or_hedge)
- we
use the seed set to finetune a Flan-T5-large model
(Chung et al. (not_a_claim)
- We refer to the processed
corpus as FACTOIDWIKI. (not_a_claim)
- Quality Analysis. (not_a_claim)
- and the Propositionizer. (not_a_claim)
- While
there does not exist a fixed standard on deciding
3 (not_a_claim)
- GPT-4 Propositionizer
Not Faithful 0.7% (3/408) 1.3% (6/445)
Not Minimal 2.9% (12/408) 2.0% (9/445)
Not Stand-alone 4.9% (20/408) 3.1% (14/445)
Table 2: Frequency of errors occurred in the generated
propositions. (not_a_claim)
- Most generated propositions are faithful (opinion_or_hedge)
- while a small portion of them are not stand-alone.
a ground truth set of propositions for a passage (opinion_or_hedge)
- (2) a proposition can be further split into
separate propositions (opinion_or_hedge)
- respectively (Table 2). (not_a_claim)
- we observe that almost all
propositions generated by both models are faithful (opinion_or_hedge)
- Sciavolino et al. (not_a_claim)
- 2021).
4.2 Dense Retrieval Models
We compare the performance of the four following
supervised or unsupervised dense retriever models. (not_a_claim)
- SimCSE can be transferred to use as an unsupervised retriever (Chen et al. (opinion_or_hedge)
- 2023b).
• Contriever (Izacard et al. (opinion_or_hedge)
- and SQuAD.
• GTR (Ni et al. (not_a_claim)
- and
NQ datasets.
4.3 Passage Retrieval Evaluation
We evaluate the retrieval performance at the passage level when the corpus is indexed at the passage (not_a_claim)
- For sentence and proposition level retrieval, we
follow the setting introduced in Lee et al. (2021b) (not_a_claim)
- To further understand how different retrieved
passages affect the downstream QA. (not_a_claim)
- We use Fusionin-Decoder (FiD (not_a_claim)
- and Grave (not_a_claim)
- We use
a T5-large sized FiD model trained on NQ dataset
in our experiments. (not_a_claim)
- and taking them as the input for language
models. (opinion_or_hedge)
- We aim to understand the implications of
using retrieved units of different granularity within
the same computational budget at inference time. (opinion_or_hedge)
- To fairly compare using different granularity in the
4 (not_a_claim)
- Retriever Granularity NQ TQA WebQ SQuAD EQ Avg. (not_a_claim)
- R@5 R@20 R@5 R@20 R@5 R@20 R@5 R@20 R@5 R@20 R@5 R@20
Unsupervised Dense Retrievers
SimCSE Passage 28.8 44.3 44.9 59.4 39.8 56.0 29.5 45.5 28.4 40.3 34.3 49.1
Sentence 35.5 53.1 50.5 64.3 45.3 64.1 37.1 52.3 36.3 50.1 40.9 56.8
Proposition 41.1 58.9 52.4 66.5 50.0 66.8 38.7 53.9 49.5 62.2 46.3 61.7
Contriever Passage 42.5 63.8 58.1 73.7 37.1 60.6 40.8 59.8 36.3 56.3 43.0 62.8
Sentence 46.4 66.8 60.6 75.7 41.7 63.1 45.1 63.5 42.7 61.3 47.3 66.1
Proposition 50.1 70.0 65.1 77.9 45.9 66.8 50.7 67.7 51.7 70.1 52.7 70.5
Supervised Dense Retrievers
DPR Passage 66.0 78.0 71.6 80.2 62.9 74.9 38.3 53.9 47.5 60.4 57.3 69.5
Sentence 66.0 78.0 71.8 80.5 64.1 74.4 40.3 55.9 53.7 66.0 59.2 71.0
Proposition 65.4 77.7 70.7 79.6 62.8 75.1 41.4 57.2 59.4 71.3 59.9 72.2
GTR Passage 66.3 78.4 70.1 79.4 63.3 76.5 54.4 68.1 71.7 80.5 65.2 76.6
Sentence 66.4 79.4 71.6 80.9 62.2 76.8 60.9 73.4 72.5 81.3 66.7 78.4
Proposition 66.5 79.6 72.2 80.9 63.2 77.4 63.3 75.0 74.9 83.0 68.0 79.2
Table 3: Passage retrieval performance (Recall@k = 5 (not_a_claim)
- 20) on five different open-domain QA datasets when
pre-trained dense retrievers work with the three different granularity from the retrieval corpus. (not_a_claim)
- Underline denotes
cases where the training split of the target dataset was included in the training data of the dense retriever.
prompts under the same computation budget (not_a_claim)
- we
set a token length limit for retrieved units. (opinion_or_hedge)
- We evaluate the percentage of questions for (not_a_claim)
- We denote our metric as EM @
l tokens. (not_a_claim)
- incorporating four-shot
demonstrations as illustrated in Figure 9.
5 How Does Granularity Influence
Passage Retrieval? (not_a_claim)
- In this section, we report (not_a_claim)
- Surprisingly, despite all of the dense retrieval models being trained
on only passage-level documents (opinion_or_hedge)
- Our
results suggest that indexing the corpus at the finergrained units improves the cross-task generalization on passage retrieval.
5.1 Passage Retrieval Performance
We report our evaluation results in Table 3. (not_a_claim)
- We
observe that retrieval by propositions outperforms
retrieval by sentences or passages on most tasks for
both unsupervised (opinion_or_hedge)
- With all dense retrievers tested, propositionlevel retrieval consistently outperforms sentence (opinion_or_hedge)
- and passage-level retrieval on average across the
five datasets. (opinion_or_hedge)
- With the unsupervised retrievers, i.e.
SimCSE (not_a_claim)
- and +9.3 (35.0% (opinion_or_hedge)
- With the supervised retrievers, proposition-level
retrieval still shows an advantage on average (opinion_or_hedge)
- yet
the sizes of improvements are smaller. (opinion_or_hedge)
- We hypothesize that this is due to these retrievers being trained
on query-passage pairs. (opinion_or_hedge)
- For instance, with DPR (opinion_or_hedge)
- and
SQuAD (not_a_claim)
- we observe that proposition (opinion_or_hedge)
- we observe that retrieval
by proposition demonstrates a clear advantage. (opinion_or_hedge)
- For
instance, most notably on SQuAD or EntityQuestions (opinion_or_hedge)
- 101 102 103
Frequency
20
40
60Recall@5
SimCSE
101 102 103
Frequency
20
40
60Recall@5
Contriever
101 102 103
Frequency
40
50
60Recall@5
DPR
101 102 103
Frequency
50
60
70
80Recall@5
GTR
Passage Sentence Proposition
Figure 3: Document retrieval recall vs. the frequency of the target entity in each question from the Entity Questions
dataset. (not_a_claim)
- Retriever Granularity NQ TQA WebQ SQuAD EQ Avg.
top-5 top-20 top-5 top-20 top-5 top-20 top-5 top-20 top-5 top-20 top-5 top-20
Unsupervised Dense Retrievers
SimCSE Passage 16.6 23.6 32.3 40.8 15.5 19.1 14.6 20.7 16.1 20.3 19.0 24.9
Sentence 20.7 28.1 36.0 44.5 18.5 21.9 19.6 25.8 19.9 25.1 23.0 29.1
Proposition 24.5 33.1 37.5 46.2 19.7 23.0 21.4 27.6 26.8 32.0 26.0 32.4
Contriever Passage 23.2 35.1 40.8 50.8 16.3 22.1 23.9 32.7 20.2 27.9 24.9 33.7
Sentence 26.0 36.8 43.4 52.9 18.4 23.9 26.7 34.7 23.7 30.3 27.6 35.7
Proposition 28.9 39.2 47.2 55.6 19.5 25.2 30.8 37.6 28.8 35.8 31.1 38.7
Supervised Dense Retrievers
DPR Passage 41.1 45.6 50.6 57.0 23.7 25.5 18.8 25.4 25.3 29.7 31.9 36.6
Sentence 40.3 45.6 51.7 57.6 24.0 26.9 21.1 27.4 28.6 32.9 33.1 38.1
Proposition 39.7 45.2 51.0 56.8 24.3 27.5 22.2 28.3 32.0 36.0 33.9 38.8
GTR Passage 39.8 46.1 49.7 55.9 23.0 25.9 29.9 35.1 37.8 39.6 36.0 40.5
Sentence 39.4 45.9 51.7 58.0 23.2 26.1 35.7 39.1 38.0 39.9 37.6 41.8
Proposition 40.0 46.9 52.5 58.4 24.2 26.5 37.8 40.4 39.2 41.0 38.7 42.6
Table 4: Open-domain QA performance (Exact Match) using Fusion-in-Decoder model (Izacard (not_a_claim)
- and Grave (not_a_claim)
- 2021)
to extract answer from top-5 (not_a_claim)
- and top-20 passages retrieved on the index of passages (not_a_claim)
- and propositions.
with 16% relative improvements.
5.2 Retrieval on Finer-grained Index ⇒
Better Cross-Task Generalization
Our results show the advantage of retrieval on
proposition-level index in cross-task generalization
settings. (not_a_claim)
- We observe that on SQuAD (opinion_or_hedge)
- and Entity
Questions (not_a_claim)
- retrieval on the proposition-level index
brings more performance gain over the passagelevel index (opinion_or_hedge)
- and sentence-level index. (opinion_or_hedge)
- To better understand where the improvements
can be attributed (opinion_or_hedge)
- we conduct an additional analysis
on Entity Questions. (opinion_or_hedge)
- As Entity Questions features
questions targeting the properties of longer-tail entities (opinion_or_hedge)
- We estimate the frequency of each entity with the
following method. (not_a_claim)
- Across all four dense retrievers (not_a_claim)
- This echoes our observation that retrieval
on proposition-level index improves the cross-task
generalization performance of dense retrievers.
5.3 Higher Passage Recall ⇒ Higher
Downstream QA Accuracy
To further understand whether the passage retrieval
on a finer-grained index achieves higher down-
6 (not_a_claim)
- we extract the answer
from the retrieved passage by a QA reader (opinion_or_hedge)
- Apart from limited exceptions (opinion_or_hedge)
- the
proposition-level index achieves the highest EM
for most retrieval tasks (opinion_or_hedge)
- and on most datasets. (opinion_or_hedge)
- In this section, we study how the choice of different
granularity used in the prompts affects the retrievalaugmented generation across open-domain QA
tasks. (not_a_claim)
- leading to better performance.
6.1 Open-domain QA Performance
Table 5 shows the evaluation results with LLaMA-
2-7B as the language model. (opinion_or_hedge)
- Across different retrievers (not_a_claim)
- Using propositions rather than passages in the
prompts, the four dense retrievers—SimCSE (opinion_or_hedge)
- Con-
Retriever (not_a_claim)
- It is interesting to note that in the
LLaMA-2-7B model (opinion_or_hedge)
- the QA accuracy on TQA (opinion_or_hedge)
- achieved by GTR with
propositions. (opinion_or_hedge)
- Nevertheless, we observe that using
sentences (opinion_or_hedge)
- and propositions in the prompts results
in higher performance than using passages for all
retrieval models on these two datasets. (opinion_or_hedge)
- We illustrate this phenomenon by an analysis
shown in Figure 4. (not_a_claim)
- Here, we investigate the position at (not_a_claim)
- which the ground truth answer appears in
the top-l retrieved words. (opinion_or_hedge)
- Specifically, we calculate the recall of the gold answer within the initial l
retrieved words with GTR working with Wikipedia
indexed in three different granularities. (not_a_claim)
- For
a fixed word retrieval budget, proposition retrieval
shows a higher success rate than sentence (opinion_or_hedge)
- and passage retrieval methods. (opinion_or_hedge)
- and Gurevych (opinion_or_hedge)
- Karpukhin et al. (not_a_claim)
- Ni et al. (not_a_claim)
- and Ermon (not_a_claim)
- and Callan (not_a_claim)
- Dai
et al. (not_a_claim)
- Sachan et al. (not_a_claim)
- Cheng et al. (not_a_claim)
- Chen et al. (not_a_claim)
- or mixed strategy retrieval (Ma
et al. (opinion_or_hedge)
- and so on to improve cross-task
generalization performance of dense retrievers.
7 (opinion_or_hedge)
- Retriever Granularity
NQ TQA WebQ SQuAD EQ Avg. (not_a_claim)
- EM EM EM EM EM EM
@100 @500 @100 @500 @100 @500 @100 @500 @100 @500 @100 @500
Closed-book 23.4 57.4 25.9 13.0 23.2 28.6
Unsupervised Dense Retrievers
SimCSE Passage 20.5 22.9 49.7 52.9 24.5 24.6 13.7 16.6 20.7 25.5 25.8 28.5
Sentence 21.1 24.3 52.1 54.2 24.2 26.1 17.7 21.5 22.9 28.3 27.6 30.9
Proposition 22.0 26.0 51.0 53.9 23.5 27.0 18.6 22.7 25.9 33.6 28.2 32.6
Contriever Passage 24.5 28.7 54.7 57.9 25.7 26.9 17.7 24.2 25.6 32.5 29.6 34.1
Sentence 25.0 30.2 56.3 59.2 26.8 29.2 22.5 28.1 26.1 34.1 31.3 36.2
Proposition 25.8 30.3 56.8 60.0 26.8 29.9 24.8 29.7 27.1 36.5 32.3 37.3
Supervised Dense Retrievers
DPR Passage 30.6 33.7 56.5 60.3 25.0 26.8 14.2 18.9 26.4 31.6 30.6 34.3
Sentence 32.5 34.1 58.3 61.7 25.4 28.0 17.6 22.1 29.8 35.6 32.7 36.3
Proposition 31.5 33.8 57.6 60.6 27.1 28.2 18.2 22.6 32.9 39.7 33.5 37.0
GTR Passage 30.0 33.9 56.9 60.0 24.5 25.9 21.5 27.4 42.2 45.3 35.0 38.5
Sentence 30.9 34.0 58.9 61.9 24.5 27.0 29.8 31.7 42.9 45.9 37.4 40.1
Proposition 32.1 33.8 58.8 62.3 25.7 29.1 32.5 33.1 43.0 48.1 38.4 41.3
Table 5: Open-domain QA performance (EM = Exact Match) with LLaMA-2-7B model (Touvron et al. (not_a_claim)
- The
context in the prompts is constructed by passage (not_a_claim)
- or propositions limiting at l = 100 or 500 tokens. (not_a_claim)
- We
prompt the LLaMA-2-7B model with four-shot demonstrations for each test case.
0 200 400
#Words
50
60
70Recall (%)
GTR / NQ
0 200 400
#Words
60
70Recall (%)
GTR / TQA
0 200 400
#Words
50
60
70Recall (%)
GTR / WebQ
0 200 400
#Words
40
50
60Recall (%)
GTR / SQuAD
0 200 400
#Words
60
70
80Recall (%)
GTR / EQ
Passage Sentence Proposition
Figure 4: Recall of the gold answer in the retrieved text limited to first k words for the GTR retriever. (not_a_claim)
- The motivation of our work echoes in part with
multi-vector retrieval (opinion_or_hedge)
- e.g. ColBERT (Khattab (opinion_or_hedge)
- and
Zaharia (not_a_claim)
- DensePhrase (Lee et al. (not_a_claim)
- and MVR (Zhang
et al. (opinion_or_hedge)
- and improve
retrieval granularity (Seo et al. (opinion_or_hedge)
- Humeau
et al. (not_a_claim)
- In line with generating retrieval units from the
original corpus (opinion_or_hedge)
- Sarthi et al. (2024) propose using
generative summaries as additional retrieval units
alongside the original text (opinion_or_hedge)
- enhancing queries with
document-level understanding. (opinion_or_hedge)
- In contrast, our
work generates propositions to improve queries
related to long-tailed entities. (not_a_claim)
- These approaches are
complementary (opinion_or_hedge)
- as they address different aspects
of retrieval enhancement. (opinion_or_hedge)
- The use of propositions as a unit of text representation dates back to the Pyramid method in
summarization evaluation (Nenkova (not_a_claim)
- and Passonneau (not_a_claim)
- with earlier formulations focusing on a structured
representation of propositions (Etzioni et al. (opinion_or_hedge)
- and Jurafsky (opinion_or_hedge)
- More recent studies
have found success in extracting free-text propositions via few-shot prompting with LLMs (Min
et al. (opinion_or_hedge)
- or fine-tuning
compact-sized models (Chen et al. (opinion_or_hedge)
- or more broadly retrieval
augmented generation (opinion_or_hedge)
- has recently emerged as
a popular paradigm for open-domain question answering (Lewis et al. (opinion_or_hedge)
- Jiang et al. (not_a_claim)
- Asai
et al. (not_a_claim)
- While earlier works provide up to
the top 100 retrieved passages for the downstream
8 (not_a_claim)
- reader (Izacard (not_a_claim)
- and Grave (not_a_claim)
- the amount of context allowed is significantly reduced when using recent large language
models (Touvron et al. (opinion_or_hedge)
- Recent efforts try to improve the quality of the reader
context by filtering or compressing the retrieved
documents (Wang et al. (opinion_or_hedge)
- Xu et al. (not_a_claim)
- in order to achiev greater
information density with a fixed context length.
8 Conclusion
This paper studies how the choice of granularity
for indexing a corpus (opinion_or_hedge)
- We hope that FACTOIDWIKI (opinion_or_hedge)
- and our findings will facilitate future research on information
retrieval (opinion_or_hedge)
- and retrieval-augmented generation. (opinion_or_hedge)
- Limitations
The scope of our current study on the granularity of retrieval corpus has the following limitations. (not_a_claim)
- (2) Types of
dense retrievers evaluated – In the current version
of the paper (not_a_claim)
- most of (opinion_or_hedge)
- In future versions, we will
include (opinion_or_hedge)
- and discuss results on a broader range of
dense retrievers. (opinion_or_hedge)
- We leave the
exploration on other languages to future work. (not_a_claim)
- Ethical Considerations
This article follows the ACL Code of Ethics. (not_a_claim)
- To the best of our knowledge (opinion_or_hedge)
- we do
not find obvious risks related to malicious harmful
effects (opinion_or_hedge)
- environmental impact (opinion_or_hedge)
- fairness considerations (opinion_or_hedge)
- or privacy considerations. (opinion_or_hedge)
- Acknowledgements
The authors sincerely appreciate anonymous reviewers for helpful discussions (not_a_claim)
- and comments. (opinion_or_hedge)
- The
authors would like to thank Xuanyu Ben Zhou (not_a_claim)
- Ruixin Hong (not_a_claim)
- Ning Dai (not_a_claim)
