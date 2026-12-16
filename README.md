# SODE — Scientific Orphan Discovery Engine (v2.0)

**Kódváz / reference scaffold.** Ez a repó a [SODE v2.0 specifikáció](https://claude.ai/artifact/LbwkHgz3VdhQy9B6BVWavB) futtatható csontváza: típusos adatszerződések, becsületességi kapuk, a `gate-then-weight` pontozás, a 15 ügynökszerep (egyelőre üres vázak), külső források konnektorai (vázak), és egy orkesztrátor, ami **becsületesen vissza tud adni nulla találatot** is.

> Fontos: ez *váz*. Az ügynökök még nem kutatnak igazi irodalmat — a cél, hogy a **szerkezet, a szabályok és a pontozás** készen álljon, és egyesével fel lehessen tölteni valódi logikával.

---

## Gyors kezdés (kezdőbarát)

Nem kell hozzá semmit telepíteni a futtatáshoz — a mag tisztán Python standard könyvtár.

```bash
cd sode

# 1) Nézd meg a 15 ügynököt
python3 -m sode.cli agents

# 2) Nézd meg a becsületességi kapukat és a területeket
python3 -m sode.cli gates
python3 -m sode.cli domains

# 3) ÉLŐ orphan-keresés egy témára (valódi Europe PMC lekérdezés!)
python3 -m sode.cli orphans --query "metformin AND (aging OR longevity)" --min-age 6 --max-age 28

# 4) ÉLŐ újdonság-ellenőrzés (mennyi már a prior art?)
python3 -m sode.cli novelty --query "spermidine AND tardigrade AND desiccation tolerance"

# 5) ÉLŐ hivatkozás-ellenőrzés (feloldás + visszavonás; elkapja a Wakefield-cikket)
python3 -m sode.cli citation --refs "10791462,9500320,999999999"

# 6) Teljes lánc egy témára (orphan -> hipotézis -> novelty+citation -> critic -> pontozás)
#    Figyelem: hálózat-kötött, több tucat soros hívás, akár 1-2 perc.
python3 -m sode.cli run --query "spermidine AND autophagy"

# 7) DEMO mód — szintetikus példákkal megmutatja a pontozást/kapuzást/rangsort
python3 -m sode.cli run --demo
```

> Az élő parancsokhoz (`orphans`, `run --query`) hálózat kell. Ebben a környezetben
> a **PubMed (NCBI)** és a **Europe PMC** engedélyezett; az OpenAlex host nem.

Tesztek (a `pytest` kell hozzá):

```bash
python3 -m pip install -e ".[dev]"
python3 -m pytest -q
```

Vagy röviden a `make` paranccsal: `make demo`, `make test`, `make agents`.

---

## Mit jelent a „0 találat”?

Ha a sima `run` azt írja, hogy **0 discoveries**, az nem hiba. A rendszer egyik alapelve (specifikáció 1.4), hogy **nyugodtan mondhatja: „most nem találtam védhető felfedezést”**. A kényszeres „muszáj találni valamit” rossz tudományhoz vezet. Amint az ügynökökbe valódi logika kerül, a `run` elkezd jelölteket termelni.

A `--demo` kapcsoló szintetikus, **egyértelműen megjelölt** (nem valódi) példákat tesz be, hogy lásd működés közben:
- a **„DEMO-STRONG”** jelölt átmegy a kapukon és előre rangsorolódik,
- a **„DEMO-HYPE”** (divatos, de gyenge újdonságú) jelöltet a **divat-sapka** (anti-hype cap) lenyomja — ez a specifikáció 7.4 szabálya.

---

## Könyvtárszerkezet

```
sode/
├── README.md                ← ez a fájl
├── pyproject.toml           ← csomag + opcionális függőségek
├── Makefile                 ← kényelmi parancsok
├── docker-compose.yml       ← Postgres + pgvector helyben
├── db/
│   └── schema.sql           ← teljes adatbázis-séma (spec 10)
├── config/
│   ├── domains.json         ← kutatási területek regisztere (bővíthető)
│   ├── sources.json         ← irodalmi / bibliometriai / adat-források
│   ├── weights.json         ← a pontozás súlyai 25/25/20/15/10/5 (spec 7.2)
│   └── settings.json        ← büdzsé, bekapcsolt ügynökök, sorrend
├── src/sode/
│   ├── contracts.py         ← típusos adatszerződések (az ügynökök „nyelve”)
│   ├── provenance.py        ← forrás-nyomkövetés (honnan jött az adat)
│   ├── budget.py            ← büdzsé-őr (token/API/compute/költség)
│   ├── gates.py             ← becsületességi kapuk (kemény szűrők)
│   ├── scoring.py           ← gate-then-weight + divat-sapka  ← VALÓS logika
│   ├── registry.py          ← ügynök-regiszter
│   ├── orchestrator.py      ← a Research Director körfolyamata
│   ├── cli.py               ← parancssori belépő
│   ├── fixtures.py          ← szintetikus demo-példák
│   ├── agents/              ← a 15 ügynökszerep (az Orphan Detector ÉLŐ)
│   └── connectors/          ← Europe PMC + PubMed ÉLŐ; OpenAlex/iCite váz
└── tests/                   ← pytest tesztek (a pontozás és a kapuk működnek)
```

---

## A két „igazi” logikát tartalmazó rész

A váz legtöbb fájlja szándékosan üres (`TODO`), de **a mag már valódi és tesztelt**:

1. **`gates.py`** — a becsületességi kapuk. Pl. nincs forrás → kiesik; kitalált „jósolt idézetszám” mért értékként → kiesik; visszatekintő módban jövőbeli bizonyíték → kiesik.
2. **`scoring.py`** — a `gate-then-weight` pontozás és a **divat-sapka**: ha nincs elég újdonság vagy bizonyíték, a magas „elérés” sem menti meg a jelöltet.
3. **`connectors/europepmc.py` + `connectors/pubmed.py`** — ÉLŐ irodalomkeresés (a Europe PMC idézetszámot is ad; `count()` a prior-art volumenhez, `resolve()` a hivatkozásokhoz).
4. **`agents/orphan_detector.py`** — ÉLŐ: életkorral normált idézet-szegénység alapú „elárvultság” pontszám, lektorált kutatási cikkekre szűrve.
5. **`agents/novelty_auditor.py`** — ÉLŐ: prior-art volumen → 0..1 újdonság-proxy + legközelebbi prior art. (0 találat = „unverified”, nem automatikusan újdonság.)
6. **`agents/citation_auditor.py`** — ÉLŐ: hivatkozások feloldása + **visszavonás-ellenőrzés** (igazoltan elkapja a visszavont Wakefield-cikket).
7. **`agents/hypothesis_generator.py` + `agents/scientific_critic.py`** — őszinte vázak: a hipotézis-szöveg **DRAFT sablon** (LLM/szakértői lépésre vár), a Critic szabály-alapú kockázati checklist, ami a sablon-drafteket 5-ös súllyal lenyomja.

> **Fontos korlát (őszintén):** a kevés idézet csak **proxy** az „elfeledettségre”, nem bizonyíték a fontosságra; a kulcsszó-egyezés pedig proxy a duplikációra. Az Orphan Detector *nyomokat* ad, a lánc többi tagja szűr — **ezek nem felfedezések**, és a hipotézis-szöveg jelenleg sablon, nem valódi tudományos állítás.

---

## Következő lépések a feltöltéshez (javasolt sorrend)

1. ~~**Konnektorok**: Europe PMC + PubMed élő.~~ ✅ kész
2. ~~**Orphan Detector**: élő, idézet-szegénység alapú elárvultság-pontszám.~~ ✅ kész
3. ~~**Hypothesis Generator + Novelty/Citation Auditor + Critic**: pontozható jelölt.~~ ✅ kész (a Novelty/Citation élő; a Generator/Critic őszinte váz)
4. **Dataset Hunter + Computational Scientist**: nyilvános adathalmazok + reprodukálható validálás (ez a következő lépés).
5. **Backtesting**: időzár (temporal firewall) + alapvonal-összehasonlítás.

A `[CARRY-OVER: confirm against v1]` jelölések a specifikációban és a kódban azokat a konkrét értékeket jelölik (pl. büdzsé-plafon), amiket a régi v1 dokumentummal kell egyeztetni.

---

## Adatbázis helyben (opcionális)

```bash
docker compose up -d
psql postgresql://sode:sode@localhost:5432/sode -f db/schema.sql   # ha nem futott le automatikusan
```
