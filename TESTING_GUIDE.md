# GameOrbit — Laptop pe Testing Guide (PyPI se pehle)

Ye guide aapke laptop pe **0.6.2** ko test karne ke liye hai — bilkul waise jaise ek naya user use karega.
Sab pass ho jaye, tab TestPyPI → phir PyPI.

**Total time:** ~30–40 minutes (manual gameplay included).

---

## Step 0 — Ek baat yaad rakhein

Aapke laptop pe jo repo hai wo *development* copy hai. Naya user **wheel** install karega.
Isliye testing **wheel se** karein, repo se nahi — warna packaging bugs pakde nahi jayenge
(pichle audit me exactly yehi hua tha: cover art wheel me hi missing thi).

---

## Step 1 — Wheel ka file laptop pe laayein

Workspace se ye file download karein:

```
dist/gameorbit-0.6.2-py3-none-any.whl
```

Ise kahin simple jagah rakhein, jaise `Desktop/gameorbit-test/`.
Agar khud build karna ho (repo se):

```bash
python -m build          # dist/ me .whl aur .tar.gz banega
python -m twine check dist/*
```

> `twine check` dono pe **PASSED** aana chahiye. Agar FAILED aaye to PyPI page tootega — upload mat karein.

---

## Step 2 — Fresh virtual environment banayein

Purani install se conflict na ho, isliye naya venv. **Repo folder ke bahar** banayein.

**Windows (PowerShell)**
```powershell
cd $HOME\Desktop\gameorbit-test
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

**macOS / Linux**
```bash
cd ~/Desktop/gameorbit-test
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

> Python **3.11 ya usse naya** chahiye. `python --version` se check karein.

---

## Step 3 — Wheel install karein

**Windows**
```powershell
pip install "gameorbit-0.6.2-py3-none-any.whl[games]"
```

**macOS / Linux**
```bash
pip install "./gameorbit-0.6.2-py3-none-any.whl[games]"
```

Check karein ki sahi version aur pygame aaya:

```bash
pip list | findstr gameorbit        # Windows
pip list | grep -i "gameorbit\|pygame"   # macOS/Linux
```

Expected: `gameorbit 0.6.2` aur `pygame-ce 2.5.x`.

> ⚠️ Agar `pygame-ce` install hi nahi hua, to `[games]` extra quote ke andar hona chahiye — `pip install gameorbit[games]` likhna zaroori hai.

---

## Step 4 — Automated preflight chalayein (5 minute, 38 checks)

Ye script workspace me hai: **`preflight.py`**. Ise bhi download karke usi folder me rakhein.

Pehle halka version (koi game window nahi khulegi):

```bash
python preflight.py --no-games
```

Sab theek ho to aakhir me ye aayega:

```
sab 22 checks PASS — ye build PyPI ke liye theek hai.
```

Ab poora test — **saari 5 game windows khulengi aur band hongi**:

```bash
python preflight.py
```

Expected output (38 checks):

```
▶ 1. Python aur platform
▶ 2. Package install          ← version, pygame, cover art package me hai
▶ 3. Dashboard start          ← launch() ne kitne ms me handle diya
▶ 4. Health aur state API     ← 5 games discover, 5/5 covers, HTML serve
▶ 5. Settings save/load       ← save + reload + restore + 422 rejections
▶ 6. Game launch / stop       ← har game: launch, duplicate→409, stop
▶ 7. Shutdown aur cleanup     ← port band, koi orphan process nahi

sab 38 checks PASS
```

Ye script khud verify karta hai: packaging, imports, API, settings persistence,
duplicate-launch protection, game lifecycle, aur clean shutdown. Ismein **koi bhi FAIL**
aaye to PyPI pe upload **na** karein — pehle wo fix karein.

> Note: `launch()` **blocking** hai (dashboard chalta rehta hai, browser khulta hai) — yehi
> asli user experience hai. Script `block=False` use karta hai taaki wo baaki checks kar sake.

---

## Step 5 — Asli user jaisa experience (manual, most important)

Ye automated script **nahi** kar sakta — aapko khud dekhna hai.

```bash
# purana tarika: sirf dashboard kholna
python -c "import gameorbit; gameorbit.launch()"
```

Ye command chalane par:
- [ ] Browser **khud** khulta hai (koi argument dene ki zaroorat nahi — yehi promise hai)
- [ ] Dashboard 5 game cards dikhata hai, **har card pe cover art** dikhta hai
- [ ] "● connected" status dikhta hai
- [ ] Search box me "sn" likhne par sirf Snake bachta hai
- [ ] Favourite star kaam karta hai aur page refresh ke baad bhi rehta hai

Dashboard band karne ke liye terminal me `Ctrl+C`.

---

## Step 6 — Har game ko khel kar dekhein (checklist)

Har game ke liye: card pe **Play** → kuch second khelein → settings badlein → **Stop** → wapis dashboard.
Sabse important: **best score restart ke baad bhi bacha rahe**.

### 🐍 Snake
- [ ] Arrow keys **aur** WASD dono chalti hain
- [ ] Khana khane par lamba hota hai, speed badhti hai
- [ ] Wall/khud se takrane par game over hota hai
- [ ] `P` se pause, `R` se restart
- [ ] HUD me score + high score dikhta hai
- [ ] Dashboard se **Speed** ya **Theme** badlein → game **band kiye bina** effect dikhe
- [ ] Best score note karein → game band → dobara kholen → **score wapis mila?**

### ⭕ Tic Tac Toe
- [ ] Mouse click se move lagta hai
- [ ] Hard difficulty pe AI **kabhi na haare** (3-4 baar khelein — draw/jeet AI ki)
- [ ] Jeet/ haar / draw ka message sahi aata hai
- [ ] Restart kaam karta hai

### 🏓 Pong
- [ ] W/S ya arrow keys se paddle chalta hai
- [ ] Ball paddle se angle ke saath bounce karta hai
- [ ] Score badhta hai, koi point par match khatam hota hai
- [ ] Difficulty badalne par ball speed change hoti hai

### 🐦 Flappy Bird
- [ ] Space / click / tap se flap hota hai
- [ ] Pipe ya zameen se takrane par game over
- [ ] Score badhta hai
- [ ] Best score restart ke baad **yaad** rehta hai

### 🔢 2048
- [ ] Arrow keys se tiles move hote hain
- [ ] Same numbers merge hote hain, naya tile spawn hota hai
- [ ] Board full hone par game over
- [ ] Best score persist karta hai

### Har game me ye bhi
- [ ] Game window ke andar se **dashboard pe wapis** jaane ka button kaam karta hai
- [ ] Game band karne ke baad koi **zombie window/process** nahi bacha (Task Manager / Activity Monitor dekhein)
- [ ] Audio sunai deta hai (agar speaker on hai) — koi cracking/latency nahi

---

## Step 7 — Settings aur data persistence

1. Dashboard me kisi game ki settings badlein (color, speed, sound off).
2. Dashboard band karein (`Ctrl+C`), phir dobara `python -c "import gameorbit; gameorbit.launch()"`.
3. Settings **waisi hi** honi chahiye.

Data folder yahan rehta hai:

| OS | Path |
| --- | --- |
| Linux/macOS | `~/.local/share/gameorbit/` |
| Windows | `C:\Users\<aapka-naam>\.local\share\gameorbit\` |

> Isolated test ke liye: `export GAMEORBIT_HOME=/tmp/go-test` (Windows: `$env:GAMEORBIT_HOME="C:\temp\go-test"`) — isse aapka asli data chhua nahi jayega.

**Windows note (known limitation):** data `%LOCALAPPDATA%` ke bajaye home folder ke andar jaata hai. Kaam karta hai, bas thoda unconventional hai — PyPI page pe "known limitations" me likh dein.

---

## Step 8 — Pause/exit ke edge cases

- [ ] Game chalte waqt dashboard band karein (`Ctrl+C`) → **game window bhi band ho jani chahiye**. Ye fail ho to release rok dein (orphan process bug).
- [ ] Port busy test: ek terminal me `python -c "import gameorbit; gameorbit.launch()"` chhod dein, doosre terminal me wahi command chalayein → log me `Port 8765 busy; using 8766 instead` aana chahiye, crash nahi.
- [ ] Game window ko **X button** se band karein → dashboard 2-3 second me "not running" dikhaye.

---

## Step 9 — Doosre Python versions pe test (agar ho sake)

Aapke paas sirf 3.13 hai? Theek hai, lekin 3.11 pe test karna valuable hai kyunki aapne `>=3.11` declare kiya hai.

```bash
py -3.11 -m venv .venv311      # Windows
python3.11 -m venv .venv311    # macOS/Linux
```
Activate karke Step 3–4 dobara chalayein (`--no-games` kaafi hai).

**Result yaad rakhein** — audit report me abhi likha hai "3.11/3.12 by inspection, not execution". Aapka test wahi gap bhar dega.

---

## Step 10 — Test suite (repo se, optional lekin recommended)

```bash
cd <repo>
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -e ".[dev,games]"
pytest -q
```

Expected: **203 passed, 1 warning**.
Agar fail ho to output ke saath mujhe bhejein — version aur platform note karein.

---

## Step 11 — TestPyPI rehearsal (asli PyPI se pehle)

Ye step **zaroori** hai: upload ki galtiyan permanent hoti hain (version number dobara use nahi ho sakta).

```bash
pip install build twine
python -m build
python -m twine check dist/*
```

1. [test.pypi.org](https://test.pypi.org) pe account banayein aur API token lein.
2. Upload:
   ```bash
   python -m twine upload --repository testpypi dist/*
   ```
3. **Naye** venv me TestPyPI se install karke preflight chalayein:
   ```bash
   pip install -i https://test.pypi.org/simple/ \
       --extra-index-url https://pypi.org/simple/ "gameorbit[games]"
   python preflight.py --no-games
   ```
   > `--extra-index-url` isliye zaroori hai kyunki fastapi/pygame TestPyPI pe nahi hain.

Sab pass? Tab aage badhein.

---

## Step 12 — Asli PyPI release

```bash
python -m twine upload dist/*
```

Uske baad ek saaf venv me **exactly** ye chalayein (jo README me likha hai):

```bash
pip install "gameorbit[games]"
python -c "import gameorbit; gameorbit.launch()"
```

Bas — browser khulna chahiye, 5 cards, cover art ke saath.

---

## Troubleshooting

| Problem | Wajah | Hal |
| --- | --- | --- |
| `pip install gameorbit[games]` → pygame nahi aaya | zsh/bash me brackets quote hue | `pip install "gameorbit[games]"` |
| `ModuleNotFoundError: pygame` | `[games]` extra ke bina install | `pip install pygame-ce` |
| Game window nahi khulta, koi error nahi | display/driver issue | terminal me `python -m gameorbit.runner` chalayein (error dikhega) |
| Audio nahi | system mixer / SDL | volume setting check karein, phir system sound test |
| `Address already in use` | purana dashboard chal raha hai | us terminal me `Ctrl+C`, ya `--port` badlein |
| Dashboard blank | cache | `Ctrl+Shift+R`, ya data folder se settings file hata dein |
| Score save nahi hua | data folder permission | data folder ka path check karein, likhne ki permission ho |

---

## Sign-off checklist (PyPI se pehle)

- [ ] `twine check dist/*` → PASSED
- [ ] `preflight.py --no-games` → 22/22 PASS
- [ ] `preflight.py` → 38/38 PASS (5 games, real windows)
- [ ] Saare 5 games khel kar dekhe (Step 6) — koi crash/visual bug nahi
- [ ] Best scores restart ke baad bhi bache
- [ ] Dashboard `Ctrl+C` karne par game windows bhi band
- [ ] Settings dashboard restart ke baad bhi bache
- [ ] Kam se kam ek doosre Python version (3.11 ya 3.12) pe install + `--no-games` pass
- [ ] TestPyPI se install karke preflight pass
- [ ] Visual: cards, covers, search, favourites — sab theek

Sab tick? Tab `twine upload dist/*`. 🚀

---

## Kya main abhi claim nahi kar sakta (honest list)

Ye cheezein audit me verify nahi hui — aapke laptop ka test inhe cover karega:

1. **Real display pe graphics kabhi nahi dekhe gaye** (sirf headless) — Step 6 isko cover karta hai.
2. **Python 3.11/3.12 kabhi execute nahi hue** — sirf code inspection.
3. **Windows/macOS pe kabhi nahi chala** — process termination aur paths POSIX pe test hue hain.
4. **Long soak test nahi hua** — 1 ghanta laga kar games launch/stop karein to leak pakda jayega.
