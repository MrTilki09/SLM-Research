# SLM Research: Küçük Dil Modeli Orkestrasyonu ile Doğrulanabilir Bilgi Çıkarımı

Bu proje, yerel olarak çalışan **küçük bir dil modelini** (LM Studio'da `qwen2.5-3b-instruct`) kodla
yöneterek metinlerden, web bağlantılarından ve PDF dosyalarından **doğrulanabilir olguları (facts)** ve
**gereksinimleri (requirements)** çıkarır ve bunları Obsidian tarzı bir not kasasına (vault) yazar.

Temel fikir şudur: Küçük model bütün işi tek başına yapmaz. Metni temizlemek, cümle ve yan cümlelere
bölmek, sonuçları kontrol etmek ve kasaya yazmak gibi işleri **kod** yapar. Model ise her parça için
yalnızca **dar ve kapalı bir seçim** yapar ("bu bir olgu mu?", "bu bir yükümlülük mü?", "hangi taraf?").
Çıkan her kayıt belgedeki **birebir alıntıya** dayanır, bu yüzden her sonuç kaynağına geri götürülüp
kontrol edilebilir. Bütün işlem bilgisayarın içinde kalır; hiçbir metin dışarı gönderilmez.

> **Bitirme projesi:** Afyon Kocatepe Üniversitesi, Bilgisayar Mühendisliği Bölümü.

---

## İçindekiler

- [Nasıl çalışır](#nasıl-çalışır)
- [Temel sonuçlar](#temel-sonuçlar)
- [Gereksinimler](#gereksinimler)
- [Kurulum](#kurulum)
- [Kullanım](#kullanım)
- [Proje yapısı](#proje-yapısı)
- [Sınırlamalar](#sınırlamalar)
- [Yazarlar](#yazarlar)

---

## Nasıl çalışır

Projenin her yerinde aynı desen kullanılır: **kod adayları bulur, model küçük ve kontrol edilebilir tek
bir adım atar, kod bu adımı kontrol eder.**

### 1. Olgu çıkarımı (facts)

```
belge / bağlantı / PDF
   │
   ▼
temizleme (kod) ─────────── HTML'den ana metin (trafilatura), menü ve altbilgiler atılır,
   │                        liste işaretleri korunur; PDF'ler pypdf ile okunur
   ▼
cümle ve yan cümle bölme (kod) ── metin cümlelere, cümleler yan cümlelere (clause) ayrılır
   │
   ▼
etiketleme (küçük model) ── her parça kapalı bir listeden tek bir etiket alır;
   │                        "fact" etiketli parçalar tutulur (job: label_clauses)
   ▼
bağımsız iddia (model + kod) ── tutulan parçadan kendi başına okunabilir kısa bir cümle yazılır;
   │                            kod, her kelimenin ana cümlede geçtiğini kontrol eder (job: write_claims)
   ▼
kontroller (kod) ── JSON şeması, birebir alıntı, tekrar eden olguların ayıklanması
   │
   ▼
kasa (vault) ── kaynak, olgu ve varlık (entity) notları; bağlantılar yeniden kurulur ve kasa denetlenir
```

- **Tokenizasyon / bölme kodla yapılır:** model metni kendisi bölmez. `chunker.py` metni kelime veya
  cümle tabanlı parçalara, ayrıca yan cümlelere ayırır. Her parça metnin **tam bir dilimidir**, bu yüzden
  alıntılar metne karşı birebir kontrol edilebilir.
- **Kasayı bağlama (Connect vault):** kasadaki olgular `nomic-embed-text` gömmeleriyle (embedding)
  karşılaştırılır; birbirine yakın çıkan çiftleri model kapalı bir listeden etiketler (`same`,
  `adds_detail`, `contradicts`, `related`, `unrelated`). Çelişkiler ve eşleşmeler `vault/Connections.md`
  dosyasında listelenir (job: `match_facts`).

### 2. Gereksinim çıkarımı (Requirements Finder)

İhale, sözleşme, politika ve yönetmelik metinlerindeki her **yükümlülüğü** (must / shall), **izni**
(may) ve **yasağı** (must not / shall not) birebir alıntı olarak listeler:

1. **Birimlere bölme (kod):** belge cümle ve yan cümle karışımı birimlere ayrılır; her birimin bölüm
   başlığı kaydedilir.
2. **Güçlü ifadeler (kod):** `shall` / `must` içeren birimler model çağrısı olmadan doğrudan tutulur.
3. **Etiketleme (küçük model):** diğer birimler için model kapalı bir listeden seçim yapar
   (job: `label_requirements`).
4. **Sınıflandırıcı (lojistik regresyon):** LM Studio'daki nomic gömme modeliyle elde edilen
   gömmeler üzerinde eğitilmiş bir **lojistik regresyon** sınıflandırıcısı (`models/req-classifier.json`),
   modelin kaçırdığı ama kendisinin emin olduğu birimleri ekler ("veya" adımı).
5. **Alanlar:** tür (yükümlülük / izin / yasak) kod kurallarıyla; taraf (kim yapmalı) ve kategori
   (teslim, uygunluk, teknik, ticari, takvim, cezalar, ...) modelin kapalı seçimleriyle; son tarih ve
   tutar desen kurallarıyla bulunur.
6. **Tuzak kuralları (kod):** bağlayıcı gibi görünen ama gereksinim olmayan cümleler (sorumluluk
   reddi, başlıklar, "İdare değerlendirecektir ..." gibi süreç cümleleri) ayıklanır.
7. **Çıktı:** bir uyumluluk matrisi, bir **"lütfen kontrol edin"** listesi (tutulmayan ama gereksinim
   belirtisi taşıyan cümleler), `should` cümlelerinden oluşan **öneriler** listesi ve **önemli tarihler**.

### 3. Ask: kasadan soru yanıtlama

Ask modu, yalnızca kasada **zaten bulunan** olguları kullanarak bir soruyu yanıtlar ve her cümlenin
hangi olgulara dayandığını gösterir:

1. **Arama (kod + gömme modeli):** iki yol birlikte kullanılır:
   - anlam: `nomic-embed-text` gömmeleri ile kosinüs benzerliği;
   - kelime: kelime kökleri üzerinde **BM25** (soruyla olgunun paylaştığı nadir kelimeler en çok sayılır).

   İki sıralama *reciprocal rank fusion* ile birleştirilir ve en iyi olgular modele verilir.
2. **Yanıt (küçük model):** yalnızca numaralı olgulardan 1–4 kısa cümle, her cümle kullandığı olgulara
   atıf yapar (job: `answer_question`).
3. **Kontrol (kod):** her cümle atıf yaptığı olgulardan çıkmalıdır (sayılar, anlamı değiştiren
   kelimeler, olumsuzluklar). Kontrolden geçemeyen cümleler çıkarılır ve gösterilir.
4. **İsteğe bağlı son adım (GLM-4.7-Flash):** sohbet sayfasındaki *"Final step: GLM 4.7 Flash"* kutusu
   işaretlenirse, bulunan olgular daha büyük bir model (`zai-org/glm-4.7-flash`, düşünme kapalı)
   tarafından 1–5 cümlelik tek bir yanıtta birleştirilir ve notlarda olmayan bilgi için bir "boşluk"
   satırı eklenir. Kod yine her cümleyi kontrol eder (job: `compose_answer`). Bu model 3B modelle aynı
   anda belleğe sığmadığı için çalışırken 3B model geçici olarak bellekten çıkarılır.

Ask kasaya hiçbir şey yazmaz; her soru `runs/ask/` altına kaydedilir.

---

## Temel sonuçlar

### Olgu çıkarımı

Test sayfalarında 62 anahtar olgu ve 12 tuzak (olgu gibi görünen ama olgu olmayan cümle) bulunur.

| Yöntem | Bulunan olgu (62) | Tutulan tuzak (12) |
|---|---|---|
| **Bu proje: kodla yönetilen qwen2.5-3b-instruct** | **60 / 62** | **0** |
| qwen2.5-3b-instruct, tek istem (tek prompt) | 18 / 62 | 0 |
| GLM-4.7-Flash (30B), tek istem | 52 / 62 | 12 / 12 |

### Gereksinim çıkarımı

| Yöntem | F1 (50 belge) | Tutulan tuzak | Not |
|---|---|---|---|
| **Bu proje: kodla yönetilen 3B model + sınıflandırıcı** | **0,832** | %22,3 | 5 katlı çapraz doğrulama (5-fold CV) |
| qwen2.5-3b-instruct, tek istem | 0,447 | %15,1 | 50 belgenin 6'sında geçerli JSON üretemedi |
| GLM-4.7-Flash (30B), tek istem | 0,759 | %64,4 | eğitim gerektirmez; 50 belge yaklaşık 3,5 saat sürdü |

Hiç görülmemiş son sette (check6) GLM ile bu proje aynı F1'e ulaştı (0,766 ve 0,762), fakat GLM tuzak
cümlelerin %73'ünü gereksinim saydı (bu proje: %20,5).

**Kısaca:** 3 milyar parametreli küçük bir model, kodla yönetildiğinde hem olgu hem gereksinim
çıkarımında 10 kat büyük bir modelin tek istemle elde ettiği sonuca ulaşır veya onu geçer. Asıl
fark tuzaklarda ortaya çıkar: büyük model tek istemle bağlayıcı gibi görünen cümleleri ayırt edemezken,
kodla yönetilen küçük model bunları ayıklar.

> **Not:** 0,832 değeri, kuralların seçildiği belge havuzunda yapılan çapraz doğrulamadan elde edilmiştir.
> Ayrıntılar ve hiç görülmemiş belge setlerindeki sonuçlar
> [`slmresearch/README.md`](slmresearch/README.md) ve [`slmresearch/NOTES.md`](slmresearch/NOTES.md)
> dosyalarındadır. Projenin tüm yöntemi ve deneyleri Türkçe proje raporunda anlatılmıştır:
> [`Proje_Raporu_SLM_Orkestrasyon.pdf`](Proje_Raporu_SLM_Orkestrasyon.pdf).

---

## Gereksinimler

| Bileşen | Açıklama |
|---|---|
| **Python** | 3.11 veya üstü (proje Windows'ta Python 3.13 ile geliştirildi) |
| **[LM Studio](https://lmstudio.ai)** | Yerel sunucusu `http://127.0.0.1:1234/v1` adresinde açık olmalı (OpenAI uyumlu API) |
| **qwen2.5-3b-instruct** | Ana model; bütün etiketleme ve seçim adımları bu modelle yapılır |
| **text-embedding-nomic-embed-text-v1.5** | Gömme modeli (yaklaşık 84 MB); gereksinim sınıflandırıcısı, Ask araması ve kasayı bağlama için. Yoksa gereksinim çalıştırması sınıflandırıcı adımı olmadan devam eder |
| **zai-org/glm-4.7-flash** *(isteğe bağlı)* | Yalnızca Ask'in isteğe bağlı son adımı ve karşılaştırma deneyleri için |

Python bağımlılıkları (`slmresearch/pyproject.toml`): `pydantic>=2`, `pyyaml`, `beautifulsoup4`,
`trafilatura>=2`, `pypdf>=5`, `numpy`, `scikit-learn`; testler için `pytest`.

---

## Kurulum

```powershell
git clone https://github.com/MrTilki09/SLM-Research.git
cd SLM-Research\slmresearch
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[test]"
```

LM Studio'da `qwen2.5-3b-instruct` modelini indirip yükleyin. Önerilen hızlar için modeli 8 paralel
istekle yükleyin:

```powershell
& "$env:USERPROFILE\.lmstudio\bin\lms.exe" load qwen2.5-3b-instruct --parallel 8 -c 16384 -y --identifier qwen2.5-3b-instruct
```

LM Studio'nun varsayılan değeri olan 4 paralel istekle de her şey çalışır, yalnızca daha yavaş olur.

Ayarlar `slmresearch/config.yaml` dosyasındadır (model adı, sunucu adresi, parçalama ayarları, kasa
klasörü vb.). Aşağıdaki komutlar `slmresearch` klasöründen çalıştırılır.

---

## Kullanım

### Web arayüzü

```powershell
.venv\Scripts\python.exe -m slmresearch serve
```

Tarayıcıda <http://localhost:8765/chat> adresini açın (port `--port` ile değiştirilebilir). Sol menüdeki
sayfalar:

| Sayfa | Adres | Ne yapar |
|---|---|---|
| **Chat** | `/chat` | Metin, bağlantı veya dosya yolu girin; **Facts**, **Requirements** veya **Ask** modunu seçin. Sağ kenardaki **Connect vault** paneli kasadaki olguları eşleştirir |
| **Eval lab** | `/stage1` | Yöntemleri test sayfalarında puanlar, raporları gösterir |
| **Method compare** | `/stage2` | Aynı mesajı 4 yöntemle çalıştırıp karşılaştırır |
| **Documents** | `/documents` | Dosyaları kasa notlarına dönüştürür |
| **Requirements** | `/requirements` | Uyumluluk matrisi: filtreleme, arama, CSV / Markdown dışa aktarma |

### Komut satırı

Belgeleri (dosya, klasör veya http(s) bağlantısı) kasaya işlemek:

```powershell
.venv\Scripts\python.exe -m slmresearch run "D:\belgeler"
```

Gereksinim çıkarımı (uyumluluk matrisi + kontrol listesi):

```powershell
.venv\Scripts\python.exe -m slmresearch run "D:\ihaleler\2027" --method requirements
```

Bağlantılar da aynı şekilde çalışır ve dosyalarla karıştırılabilir:

```powershell
.venv\Scripts\python.exe -m slmresearch run https://www.law.cornell.edu/cfr/text/21/11.10 --method requirements
```

Her çalıştırma `runs/<zaman>/` altına bir klasör yazar (`run-report.md`; gereksinimler için ayrıca
`requirements.csv`, `requirements-review.csv`, `requirements-recommendations.csv`). Bağlantılardan
indirilen sayfalar `data/fetched/<tarih>/` altına kaydedilir.

Diğer komutlar:

| Komut | Ne yapar |
|---|---|
| `ingest <sayfalar>` | sayfa → kontrol edilmiş olgular → `vault/inbox` notu (`--job extract_facts` veya `label_clauses`) |
| `eval <job>` | bir job'ı test verisine karşı puanlar (`--runs`, `--replay`, `--scorer`, `--baseline every-clause`) |
| `clauses <yollar>` | sayfaların yan cümlelerini modelsiz olarak satır satır yazdırır |
| `relink` | kasadaki bütün otomatik bağlantı bloklarını yeniden üretir |
| `check-vault` | kasayı denetler: bağlantılar çözülüyor mu, adlar benzersiz mi, her olgunun kaynağı var mı |
| `compare` | birden fazla eval çalıştırmasından tek bir karşılaştırma tablosu üretir |
| `reqeval <runs>` | Requirements Finder deneylerini puanlar (ör. `S3`, `S30`: tek istem karşılaştırmaları) |
| `reqclf-train` | gereksinim sınıflandırıcısını yeniden eğitir → `models/req-classifier.json` |
| `reqexp` | herkese açık ReqExp veri setinde cümle düzeyinde gereksinim / değil testi |

Faydalı seçenekler: `--workers N` (aynı anda kaç model çağrısı; LM Studio'nun paralel ayarıyla
eşleştirin), `--vault <klasör>`, `--no-classifier`, `--model` ve `--reasoning` (başka bir model ve onun
düşünme ayarı ile çalıştırmak için).

### Testler

Testler LM Studio gerektirmez:

```powershell
.venv\Scripts\python.exe -m pytest -q tests
```

---

## Proje yapısı

```
SLM-Research/
├── slmresearch/                 Python paketi ve deney alanı
│   ├── src/slmresearch/         kaynak kod
│   │   ├── cli.py               komut satırı (python -m slmresearch ...)
│   │   ├── cleaner.py           HTML / PDF / metin temizleme
│   │   ├── chunker.py           cümle, yan cümle ve parça bölme
│   │   ├── fetcher.py           http(s) bağlantılarını indirme ve kaydetme
│   │   ├── jobs.py              job yükleme, LM Studio istemcisi, çağrı kayıtları
│   │   ├── pipeline.py          olgu çıkarım akışı
│   │   ├── runner.py            `run` komutu: belgeler → kasa + rapor
│   │   ├── cues.py              gereksinim ipuçları, tür / tarih / tutar kuralları
│   │   ├── reqclf.py            gömmeler üzerinde lojistik regresyon sınıflandırıcısı
│   │   ├── reqeval.py           gereksinim deneyleri ve puanlama
│   │   ├── evaluate.py, verify.py   olgu puanlama ve alıntı doğrulama
│   │   ├── ask.py               Ask: BM25 + gömme araması, yanıt ve kontrol
│   │   ├── vault.py, vaultgraph.py, vaultmatch.py   kasa yazma, bağlama, denetleme
│   │   ├── models.py            LM Studio'da model yükleme / boşaltma
│   │   ├── web.py               yerel web sunucusu
│   │   └── *.html               arayüz sayfaları (chat, documents, requirements, ...)
│   ├── jobs/                    her model adımı için job.yaml + prompt.md + schema.json + checks.py
│   ├── models/                  eğitilmiş gereksinim sınıflandırıcısı
│   ├── data/                    test sayfaları, gereksinim belgeleri, indirilen sayfalar
│   ├── docs/                    yöntem kılavuzu ve veri akışı (PDF)
│   ├── tests/                   pytest testleri
│   ├── vault/                   Obsidian tarzı kasa (sources, facts, entities, inbox)
│   ├── config.yaml              ayarlar
│   ├── README.md                Requirements Finder ayrıntılı açıklaması (İngilizce)
│   ├── DEMO.md                  gerçek bir ihale üzerinde örnek çıktı
│   └── NOTES.md                 bütün deneylerin geçmişi (işe yaramayanlar dahil)
├── research notes/              araştırma notları
├── test-data/                   olgu çıkarımı test sayfaları
└── *.md, *.pdf                  proje istemleri ve arka plan belgeleri
```

### Job yapısı

Modelin attığı her adım `slmresearch/jobs/<ad>/` altında ayrı bir **job** olarak tanımlanır:

| Dosya | İçerik |
|---|---|
| `job.yaml` | job'ın adı, girdileri, birim türü ve model ayarları |
| `prompt.md` | modele giden istem |
| `schema.json` | modelin uyması gereken JSON şeması (kapalı seçim listeleri) |
| `checks.py` | model çıktısını kontrol eden kod |

Başlıca job'lar: `label_clauses`, `write_claims`, `extract_facts`, `label_requirements`,
`check_requirement`, `pick_party`, `pick_category`, `pick_fields`, `match_facts`, `answer_question`,
`compose_answer` ve tek istem karşılaştırması için `extract_requirements`.

---

## Sınırlamalar

- **Yalnızca İngilizce** belgeler için ayarlanmıştır (ihaleler, gizlilik ve hizmet sözleşmeleri,
  üniversite BT politikaları, ABD / AB yönetmelikleri). Başka belge türlerinde sonuçlar daha düşük olabilir.
- Gereksinim çıkarımı yeni belgelerde bazı gereksinimleri kaçırır; "lütfen kontrol edin" listesini
  okumak en ucuz iyileştirme yoludur. Matrisi bir teklif için tek uyumluluk kontrolü olarak kullanmayın.
- Taraf ve kategori alanları kesin cevap değil, ilk sıralama olarak görülmelidir.
- Taranmış (metin katmanı olmayan) PDF'lerden bir şey çıkmaz; önce OCR uygulanmalıdır.

---

## Yazarlar

- **Eyüphan Tilki**
- **Ahmet Enes Selek**

Afyon Kocatepe Üniversitesi, Bilgisayar Mühendisliği Bölümü

**Danışman:** Dr. Öğr. Üyesi Kerem Gencer
