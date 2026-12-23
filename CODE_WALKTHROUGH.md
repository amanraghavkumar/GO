# GameOrbit — Code Walkthrough (khud samajhne ke liye)

Ye doc isliye hai ki aap **har file explain** kar sakein — kisi interview, viva,
ya contributor ke sawaal pe. Padhne ke baad aapko "ye kaam kaise karta hai"
khud bata pana chahiye, ratna nahi.

**Padhne ka tareeka:** har section padhne ke baad wo file khol kar dekh lein.
Total ~2 ghante. Ek baar me sab mat karein — 3 din me baant lein.

---

## 1. Sabse pehle: poora design ek line me

> **Har game ek alag process hai. Dashboard ek chhota server hai jo unhe chalata hai.**

Bas. Poora project isi ek idea pe khada hai. Baaki sab detail hai.

```
User                  Dashboard (1 process)              Games (alag processes)
─────                 ──────────────────────              ─────────────────────
browser  ──HTTP──►    FastAPI app          ──spawn──►     python -m gameorbit.runner
   ▲                  ├─ registry                         ├─ snake
   │                  ├─ launcher                         ├─ tictactoe
   └──WebSocket──◄──── ├─ settings                         ├─ pong
        live state     └─ themes                            ├─ flappybird
                                                            └─ game2048
                       games settings ke liye dashboard ko
                       poll karte hain (GET /api/games/{id}/settings)
```

**Kyun alag process?** Kyunki pygame ek global singleton hai — ek process me do
pygame windows theek se nahi chalte. Isliye har game apna process. Isse ek game
crash ho to dashboard zinda rehta hai.

---

## 2. File map — kaun kya karta hai

| File | Kaam | Lines |
| --- | --- | --- |
| `gameorbit/__init__.py` | Public API: `launch()`. Server start karta hai. | ~140 |
| `gameorbit/__main__.py` | `python -m gameorbit` se `launch()` call | chhoti |
| `gameorbit/launcher.py` | Child processes spawn/stop/restart, duplicate check | ~250 |
| `gameorbit/runner.py` | Child process ka entry: settings load, game run | chhoti |
| `gameorbit/registry.py` | `GameDefinition`, `SettingDefinition`, `GameRegistry` | ~200 |
| `gameorbit/discovery.py` | `gameorbit.games.*` ko import karke registry bhar deta hai | chhoti |
| `gameorbit/config.py` | Data folder paths, atomic file write, path traversal guard | ~120 |
| `gameorbit/settings.py` | Settings load/save + **validation** | ~180 |
| `gameorbit/preferences.py` | Favourites, recently played | ~100 |
| `gameorbit/themes.py` | Dashboard ke light/dark themes | ~80 |
| `gameorbit/dashboard/app.py` | FastAPI routes, WebSocket, middleware | ~460 |
| `gameorbit/dashboard/static/` | `index.html`, `app.js`, `style.css` | frontend |
| `gameorbit/games/<id>/` | Ek game = ek folder (logic, render, settings, cover) | har game ~600 |

**Padhne ka order:** `registry.py` → `discovery.py` → `launcher.py` →
`runner.py` → `dashboard/app.py` → ek game (`snake/`) → `__init__.py`.
Isi order me samajh aata hai, kyunki isi order me cheezein build hoti hain.

---

## 3. Har module ka core — "ye kya karta hai" ek paragraph me

### `registry.py` — sabse pehle ye
`GameDefinition` ek game ki poori definition hai: `id`, `name`, `entrypoint`
(jaise `"gameorbit.games.snake:run"`), aur `settings` ki list.
`SettingDefinition` batata hai ek setting kaisi hai: `key`, `type`
(`range`/`choice`/`color`/`boolean`), `default`, min/max ya options.

`GameRegistry` in definitions ka dictionary hai — register, get, search, all.

**Kyun important:** game ka poora "contract" yahi hai. Dashboard ko games ke
baare me kuch hardcode nahi karna padta — wo registry padhta hai.

### `discovery.py` — games khud kaise mil jate hain
`gameorbit.games` package ke andar har submodule import karta hai, aur har game
apne aap ko register karta hai (module import hote hi `register_game(...)` call
hota hai). Saath me `entry_points` bhi check karta hai — isse third-party
package bhi apna game add kar sakta hai.

**Kyun important:** naya game add karne ke liye core me ek line bhi change
nahi karni padti. Sirf folder banao. Yahi asli modularity hai.

### `launcher.py` — process manager
`launch(game_id)` → `subprocess.Popen([python, "-m", "gameorbit.runner"])`.
Env me `GAMEORBIT_GAME_ID` aur `GAMEORBIT_DASHBOARD_URL` daal deta hai, taaki
child ko pata ho wo kaunsa game hai aur settings kahan se lein.

`stop()` → `terminate()`, phir wait, phir `kill()` agar na maane.
`_lock` se ek waqt me ek hi launch — warna do click se do windows khul jatin.

**Ek detail jo aksar poocha jata hai:** duplicate check aur spawn **ek hi lock
hold** me hone chahiye, warna check ke baad aur spawn ke beech doosri request
ghus sakti hai. Ye bug audit me pakda gaya tha.

### `runner.py` — child ka entry point
Child process yahan aata hai. Pehle `discover_games()` call karta hai (warna
settings schema nahi milega), phir game ka id env se padhta hai, settings load
karta hai, phir game ka `run()` call karta hai.

**Kyun `discover_games()` pehle:** settings load karne ke liye game ki
`SettingDefinition` list chahiye — wo registry me hai. Registry bharne ke liye
discovery chahiye. Ye dependency audit me miss ho gayi thi.

### `config.py` — files kahan jate hain
`GAMEORBIT_HOME` env → warna `XDG_DATA_HOME/gameorbit` → warna
`~/.local/share/gameorbit`. Tests isi env se temp folder use karte hain, taaki
aapka asli data na chhue.

`atomic_write_text()`: pehle temp file me likho, phir `os.replace()`. Isse
crash hone par aadhi likhi file nahi bachti. (Direct write me crash = data loss.)

Path traversal guard: user-supplied naam me `../` na ho, warna data folder ke
bahar likh diya ja sakta hai.

### `settings.py` — validation ka ghar
`update(game, patch)` → har key registry ke `SettingDefinition` se check hoti
hai: key exist karti hai? type sahi hai? min/max range me hai? choice allowed
hai? Galat ho to `SettingsError` → API 422 deta hai.

**Kyun server-side:** client (browser) pe bharosa nahi kar sakte. Aur game ka
code bhi crash na ho galat values se.

### `dashboard/app.py` — glue
- `create_app()` — FastAPI app banata hai
- `GET /` — dashboard HTML (CSS/JS inline, bootstrap data embedded)
- `GET /api/state` — saare games ki live state
- `POST /api/games/{id}/launch|stop|restart` — launcher ko call
- `PUT /api/games/{id}/settings` — validate + save + WebSocket broadcast
- `GET /api/games/{id}/settings` — **game child isi ko poll karta hai**
- `@app.websocket("/ws")` — live updates browser tak
- middleware — non-loopback `Origin` se aane wali POST ko 403

**Kyun WebSocket:** browser ko har second poll karne ke bajaye, server khud
bata deta hai jab kuch badle.

### `games/snake/` — ek game ka structure
- `game.py` — main loop: events, update, draw, quit
- `settings.py` — `SETTINGS` list (defaults + ranges) aur `BUILD_DEFINITION()`
- `themes.py` — colour palettes
- `audio.py` — sound effects
- `poller.py` — dashboard se settings poll (thread), badle to apply
- `assets/` — cover SVG

**Ye pattern har game me same hai** — isliye naya game copy-paste se shuru hota
hai, phir logic badalte hain.

---

## 4. Ek request ka poora safar (ye samajh liya to sab samajh gaye)

User "Play" dabata hai:

```
1. app.js  → POST /api/games/snake/launch
2. app.py  → launcher.launch("snake")
3. launcher → subprocess.Popen([python, -m, gameorbit.runner], env={GAME_ID=snake, DASHBOARD_URL=...})
4. runner.py → discover_games() → settings load → snake ka run()
5. snake/game.py → pygame window khulti hai, loop chalta hai
6. snake/poller.py → har second GET /api/games/snake/settings
7. User dashboard me speed badalta hai
8. app.js → PUT /api/games/snake/settings {speed: 12}
9. app.py → validate → save → WebSocket broadcast
10. poller ko naya version dikhta hai → speed live apply (game restart nahi)
```

Har step pe agar aap bata sakte hain "yahan kya ho raha hai aur kyun", to aap
code ke owner hain.

---

## 5. 12 sawaal jo aapse ho sakte hain (aur jawaab)

1. **Games alag process kyun?** pygame global singleton hai; crash isolation;
   ek game ka hang dashboard ko na maare.
2. **Settings live kaise apply hote hain?** Child `GET /api/games/{id}/settings`
   poll karta hai, version/hash compare karta hai, badla to apply. Restart
   sirf structural keys pe (jaise board size).
3. **Naya game add kaise karenge?** `gameorbit/games/<name>/` folder, ek
   `GameDefinition` register karo, discovery khud utha legi. Core me change nahi.
4. **Registry kyun, hardcode kyun nahi?** Dashboard generic rehta hai — naya
   game add karne pe frontend nahi chhedna padta.
5. **Duplicate launch kaise rokte hain?** Launcher me lock; check aur spawn ek
   hi lock hold me. Doosri request ko `GameAlreadyRunningError` → HTTP 409.
6. **Settings save safe kaise?** Validation server-side, phir atomic write
   (temp file + `os.replace`) — crash par file aadhi nahi bachti.
7. **Data kahan store hota hai?** `~/.local/share/gameorbit` (ya
   `GAMEORBIT_HOME`), package ke andar nahi — isliye upgrade pe data na udta hai.
8. **Security?** Sirf loopback bind. Non-loopback `Origin` wali state-changing
   request 403. Path traversal guard. Koi `shell=True` nahi.
9. **Test kaise likhe hain?** Unit (game logic, settings validation) + API
   integration (TestClient) + lifecycle (real subprocess). Game logic ke liye
   headless `SDL_VIDEODRIVER=dummy`.
10. **Python versions?** 3.10–3.15, CI matrix me. 3.9 nahi kyunki Pydantic
    `X | Y` annotation runtime pe evaluate karta hai — 3.9 pe `TypeError`.
11. **Dashboard offline kaise chalta hai?** `GET /` CSS/JS inline karta hai aur
    bootstrap state embed karta hai; `app.js` fetch fail hone par usi se render
    karta hai.
12. **Scale karega 100 games tak?** Registry lookup O(1), discovery linear
    import (theek hai). Limit: dashboard grid virtualize nahi karta, ~100 cards
    ke baad slow. Fix: virtualization.

---

## 6. Ab isko apna banane ke 7 kaam (ye zaroori hai)

Sirf padhna kaafi nahi. Ye karke code sach me aapka ho jayega:

1. **Ek chhota feature khud add karein** — jaise dashboard pe "total games
   played" counter, ya ek naya colour theme. Chhota rakhein, samajh ke karein.
2. **Ek game ka ek hissa khud badlein** — Snake ki speed curve, ya Pong ka
   paddle size. Dekhein test pass rehte hain ya nahi.
3. **Ek bug khud dhoondhein** — `break`/`continue` logic, edge cases. Audit
   report me jo "remaining issues" hain, unme se ek uthayein.
4. **README apne shabdon me likhein** — copy-paste na karein. Aapka project
   kya karta hai, 5 line me, apni bhasha me.
5. **Ek test khud likhein** — koi simple case jo abhi cover nahi hai.
6. **Har file par ek comment jodein** jo aapko samajh aaya wo bataye.
7. **Commit history apni, aaj se** — chhote commits, apne shabdon me:
   ```
   git commit -m "add dashboard stats counter"
   git commit -m "fix snake wrap-around edge case"
   ```
   Ye asli history hai, aur ye aapki hai.

**Sabse important:** kisi dost ko 10 minute me code samjhayein. Jahan atke,
wahan aapko wo hissa dobara padhna hai.

---

## 7. Honest position (jo aap likh sakte hain)

Agar kahin poocha jaye, ye kehna bilkul theek hai aur professional lagta hai:

> "Maine GameOrbit banaya — architecture aur design mere hai, aur code likhne
> me AI tools ki help li. Har module main samajh sakta hoon aur maintain kar
> sakta hoon."

Ye jhooth se **behtar** hai, kyunki:
- Verify ho sakta hai (aap explain kar sakte hain)
- Izzat kam nahi hoti — aaj har developer AI use karta hai
- College/company ke rules ka ullanghan nahi hota

Aur jhooth ka risk: ek technical sawaal pe pakde gaye, to poora project
shak me aa jata hai.
