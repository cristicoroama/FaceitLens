const LABELS = { dust2: "Dust2", pool_day: "Pool Day", cbble: "Cobblestone" };

function mapName(map) {
  const k = (map || "").toLowerCase().replace(/^(de|cs|ar)_/, "").replace(/\s+/g, "_");
  if (!k) return "Unknown";
  return LABELS[k] || k.charAt(0).toUpperCase() + k.slice(1);
}

export function aboutText(player) {
  if (!player || !player.nickname) return "";
  const s = player.stats || {};
  const all = player.map_stats || [];
  const enough = all.filter((m) => m.matches >= 10);
  const most = all.slice().sort((a, b) => b.matches - a.matches)[0];
  const best = enough.slice().sort((a, b) => (b.win_rate || 0) - (a.win_rate || 0))[0];
  const parts = [];
  const lvl = player.skill_level ? ` at level ${player.skill_level}` : "";
  const elo = player.elo != null ? ` with ${Number(player.elo).toLocaleString("en")} ELO` : "";
  parts.push(`${player.nickname} plays CS2 on FACEIT${lvl}${elo}.`);
  if (s.matches) {
    const wr = s.win_rate ? ` with a ${s.win_rate}% win rate` : "";
    const kd = s.avg_kd ? ` and a ${s.avg_kd} K/D` : "";
    parts.push(`The stats cover ${Number(s.matches).toLocaleString("en")} matches${wr}${kd}.`);
  }
  if (best) parts.push(`The strongest map is ${mapName(best.map)} with a ${Math.round(best.win_rate)}% win rate in ${best.matches} matches.`);
  if (most && (!best || most.map !== best.map)) parts.push(`Most played: ${mapName(most.map)} with ${most.matches} matches.`);
  if (player.form && /^\d+-\d+$/.test(player.form)) {
    const [w, l] = player.form.split("-");
    parts.push(`Last ${Number(w) + Number(l)} matches: ${w} wins, ${l} losses.`);
  }
  const names = (player.nickname_history || [])
    .map((n) => (typeof n === "string" ? n : n?.nickname))
    .filter((n) => n && n.toLowerCase() !== player.nickname.toLowerCase())
    .slice(0, 3);
  if (names.length) parts.push(`Previously known as ${names.join(", ")}.`);
  return parts.join(" ");
}
