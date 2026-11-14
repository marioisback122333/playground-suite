# Chroma Survivor // Cyber Havoc

A fast, neon arcade survival game built with plain HTML, CSS, and JavaScript. Pick a combat vessel, kite the cybernetic horde, collect XP, choose upgrades, and survive long enough to defeat the titan waves.

## Arcade roster

The site includes seven standalone games, all linked through the **Chroma Arcade** dock:

- Chroma Survivor — roguelite horde survival
- Cyber Drift — neon highway racer
- Cyber Snake 360 — analog snake arena
- Galaxy Invaders — bullet-hell space shooter
- Neon Breaker — brick-breaking arcade action
- Cyber Flap — one-tap laser-gate flyer
- Quantum 2048 — tile-merging puzzle

## Play locally

This is a zero-build static site. From the project directory, run:

```bash
python3 -m http.server 4173
```

Open <http://localhost:4173> and use **WASD** or the arrow keys to move, the mouse to aim, and **Space** or **Shift** to dash.

## Deploy to GitHub Pages

Publish the repository root as the Pages source. No build command or output directory is required.

## Test on Cloudflare Pages

Create a Cloudflare Pages project connected to this repository with:

- **Build command:** leave blank
- **Build output directory:** `/`
- **Root directory:** `/`

Cloudflare Pages will serve `index.html` directly. The included `_headers` file adds safe caching and browser security headers.
