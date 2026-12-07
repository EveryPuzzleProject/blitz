// The reader form of xd, shared by the puzzle page and the harvest results page (one parser, so the two
// cannot drift). Served beside the puzzle page: /review/puzzle/xd.js locally (blitz puzzle serve) and on the site.
// blitz run/folder.py parse_xd: headers, blank lines, grid, blank lines, clues, notes
function parseXd(text) {
  const lines = (text || '').replace(/\r\n/g, '\n').replace(/^﻿/, '').split('\n');
  let i = 0; const headers = {};
  while (i < lines.length && lines[i].trim()) { const k = lines[i].indexOf(':'); if (k > 0) headers[lines[i].slice(0, k).trim()] = lines[i].slice(k + 1).trim(); i++; }
  while (i < lines.length && !lines[i].trim()) i++;
  const CLUE = /^([AD])(\d+)\.\s+(.*?)(?:\s+~\s+(\S*))?\s*$/, ALT = /^([AD])(\d+)\s*\^\s*([A-Za-z][\w-]*):\s*(.*?)\s*$/;
  const grid = [];
  while (i < lines.length && lines[i].trim() && !CLUE.test(lines[i].trim()) && !ALT.test(lines[i].trim())) { grid.push(lines[i].trim()); i++; }
  const clues = {}, order = [], notes = [];
  for (const ln of lines.slice(i)) {
    const s = ln.trim(); if (!s) continue;
    let m = s.match(CLUE), a = s.match(ALT);
    if (m) { const k = m[1] + m[2]; if (!(k in clues)) { clues[k] = {dir: m[1], num: +m[2], set: '', text: m[3].trim(), answer: m[4] || ''}; order.push(k); } }
    else if (a) { const k = `${a[1]}${a[2]}^${a[3]}`; if (!(k in clues)) { clues[k] = {dir: a[1], num: +a[2], set: a[3], text: a[4].trim(), answer: ''}; order.push(k); } }
    else notes.push(s);
  }
  return {headers, grid, clues, order, notes};
}
