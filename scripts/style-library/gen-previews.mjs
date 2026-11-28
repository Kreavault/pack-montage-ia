#!/usr/bin/env node
/**
 * Génère les previews verticales d'un style : preview/<card-id>.mp4 (la
 * timeline capturée image par image, 15 i/s, 8 s au plus) + preview/<card-id>.png
 * (poster : l'image à ~60 % de la timeline).
 *
 *   node scripts/style-library/gen-previews.mjs style-library/12-nathan-hodgson [...]
 *
 * Lit style.json pour la liste des cartes ; data-composition-id extrait du
 * HTML. Format 304x540 (9:16). Nécessite playwright (sans navigateur : il pilote
 * le chrome-headless-shell de HyperFrames) + ffmpeg.
 *
 * Plus de recordVideo : il exige le FFmpeg de Playwright (non installé) et
 * bloquait la page si l'on y appelait tl.seek(t>0) (deadlock constaté le 18/08).
 * Hors recordVideo, le seek est sûr.
 */
import { chromium } from "playwright";
import { headlessChromePath } from "../lib/headless-chrome.mjs";
import { pathToFileURL } from "url";
import { execFileSync } from "child_process";
import fs from "fs";
import os from "os";
import path from "path";

const args = process.argv.slice(2);
const onlyArg = args.find((a) => a.startsWith("--only="));
const only = onlyArg ? onlyArg.slice(7) : null; /* sous-chaîne d'id de carte */
const styles = args.filter((a) => !a.startsWith("--"));
if (!styles.length) {
  console.error("usage: gen-previews.mjs <style-dir> [...] [--only=<substr-id>]");
  process.exit(1);
}

const FPS = 15; /* cadence des aperçus (images capturées par seconde de timeline) */

// le chrome-headless-shell de HyperFrames, pas un navigateur Playwright téléchargé
const b = await chromium.launch({ executablePath: headlessChromePath() });
for (const styleDir of styles) {
  const manifest = JSON.parse(fs.readFileSync(path.join(styleDir, "style.json"), "utf8"));
  const outDir = path.join(styleDir, "preview");
  fs.mkdirSync(outDir, { recursive: true });

  for (const card of manifest.cards) {
    if (only && card.id.indexOf(only) === -1) continue;
    const file = path.join(styleDir, card.file);
    if (!fs.existsSync(file)) { console.log("SKIP missing", card.id); continue; }
    const comp = (fs.readFileSync(file, "utf8").match(/data-composition-id="([^"]+)"/) || [])[1];
    if (!comp) { console.log("SKIP no comp id", card.id); continue; }
    try {
      /* Image par image, timeline en pause et positionnée (seek) : déterministe comme un
         rendu HyperFrames, et sans le FFmpeg de Playwright (recordVideo), que le pack
         n'installe pas. Les images sont assemblées par le FFmpeg du système. */
      const vdir = fs.mkdtempSync(path.join(os.tmpdir(), "hf-preview-"));
      const ctx = await b.newContext({ viewport: { width: 304, height: 540 } });
      const pg = await ctx.newPage();
      await pg.goto(pathToFileURL(file).href);
      await pg.addStyleTag({ content: "html { zoom: 0.28148; }" });
      await pg.waitForTimeout(600);
      const dur = await pg.evaluate((id) => (window.__timelines || {})[id]?.duration() || 0, comp);
      if (!dur) { console.log("SKIP no timeline", card.id); await ctx.close(); continue; }
      const played = Math.min(dur, 8);
      const n = Math.max(1, Math.ceil(played * FPS));
      for (let i = 0; i < n; i++) {
        await pg.evaluate(([id, t]) => { const tl = window.__timelines[id]; tl.pause(); tl.seek(t, false); }, [comp, i / FPS]);
        await pg.screenshot({ path: path.join(vdir, `f${String(i).padStart(4, "0")}.png`) });
      }
      await ctx.close();
      const mp4 = path.join(outDir, `${card.id}.mp4`);
      execFileSync("ffmpeg", ["-v", "error", "-y", "-framerate", String(FPS), "-i", path.join(vdir, "f%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "26", "-an", mp4]);
      /* poster : l'image à ~60 % de la timeline */
      const poster = path.join(vdir, `f${String(Math.min(n - 1, Math.round(n * 0.6))).padStart(4, "0")}.png`);
      fs.copyFileSync(poster, path.join(outDir, `${card.id}.png`));
      fs.rmSync(vdir, { recursive: true, force: true });
      console.log("ok", card.id, dur.toFixed(1) + "s");
    } catch (e) {
      console.log("ERR", card.id, e.message.split("\n")[0]);
    }
  }
}
await b.close();
