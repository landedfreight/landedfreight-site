/* Links to the word game from the rest of the site: a small box on the home page after "What we're watching"
   and a "Freight word game" link in every footer, after Deals archive. Every page loads this file (scripts/build_trackers.py
   and scripts/build_public.py put it there), and it shows nothing before SHOW_FROM. To move the date, change that one line.
   To see the links early, add #game-links to a page's address. */
(function () {
  const SHOW_FROM = Date.UTC(2027, 0, 11, 6); // midnight Central, Monday, January 11, 2027
  if (Date.now() < SHOW_FROM && location.hash !== "#game-links") return;

  const deals = document.querySelector('.flinks a[href$="deals/"]');
  if (deals && !location.pathname.startsWith("/sort-and-seg")) deals.insertAdjacentHTML("afterend", '<a href="/sort-and-seg/">Freight word game</a>');

  const watch = document.querySelector("section.watch");
  if (!watch) return;
  const box = (x, y, c) => `<rect x="${x}" y="${y}" width="21" height="13" rx="1.5" fill="${c}"/>`;
  const load = [["#0d7680", "#f3922b", "#0d7680", "#2257a6"], ["#bf2f1d", "#0d7680", "#ffd447", "#0d7680"]]
    .map((row, r) => row.map((c, i) => box(8 + i * 23, 5 + r * 15, c)).join("")).join("");
  watch.insertAdjacentHTML("beforeend", `<style>
.wgame{display:flex;align-items:center;gap:12px 20px;margin-top:28px;padding:14px 18px;background:var(--card);border-left:5px solid var(--teal);color:var(--ink);text-decoration:none}
.wgame svg{flex:none;width:106px;height:62px}.wgame span{flex:1 1 auto;font-size:15px;line-height:1.45}.wgame b{display:block;font-size:17px;font-weight:800}
.wgame i{flex:none;font-style:normal;font-weight:700;font-size:15px;line-height:44px;padding:0 20px;border-radius:4px;background:var(--teal);color:var(--bg)}
.wgame:hover b{text-decoration:underline}
@media(max-width:640px){.wgame{flex-wrap:wrap}.wgame span{flex:1 1 0}.wgame svg{width:82px;height:48px}.wgame i{flex:1 1 100%;text-align:center}}
</style><a class="wgame" href="/sort-and-seg/"><svg viewBox="0 0 106 62" aria-hidden="true">${load}<path fill="#1a1817" d="M2 35H104L100 48H7Z"/><path fill="#b8325a" d="M7 48H100L97 56H11Z"/><path fill="none" stroke="#2b7580" stroke-width="3" stroke-linecap="round" d="M2 58q8.500 -5 17 0t17 0t17 0t17 0t17 0t17 0"/></svg>
<span><b>How well do you speak freight?</b>16 containers. 4 groups. Can you sort them? Play Sort &amp; Seg, our word puzzle.</span><i>Play</i></a>`);
})();
