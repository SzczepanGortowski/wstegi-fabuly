/* Wstęgi fabuły: wykres fabuły (storyline) z danymi z potoku LLM.
 * Bez bibliotek: SVG budowane ręcznie. Dane: dane/<książka>.json, tekst rozdziałów: dane/<książka>/<id>.json.
 * Wszystkie napisy z danych wstawiamy przez textContent (dane pochodzą z modelu językowego). */
'use strict';

const KSIAZKA = new URLSearchParams(location.search).get('ksiazka') || 'lalka';
const NS = 'http://www.w3.org/2000/svg';
const OS_SZER = 172;      // szerokość kolumny z etykietami osi pionowej
const GORA = 14;          // margines nad wykresem
const DOL = 58;           // pasek nastroju + etykiety rozdziałów + tomy
const MAKS_MIEJSC = 16;   // więcej wierszy miejsc → „inne miejsca”
const MAKS_GRUB = 10;     // najgrubsza wstęga (px): bez dużych nasyconych plam
const grubosc = (w, miejsce) => Math.max(1.5, w * Math.min(MAKS_GRUB, miejsce));

// Paleta kategoryczna (zwalidowana skryptem validate_palette.js, sąsiednie pary, oba motywy).
const PALETA = {
  light: ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2'],
  dark: ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef'],
};
const SZARY = { light: '#9aa0b4', dark: '#5b6280' };
const ROZBIEZNA = { light: ['#2370cd', '#b9bdca', '#dc3c3d'], dark: ['#519ced', '#4f5570', '#eb6263'] };
const SEKWENCYJNA = { light: ['#b6d5f8', '#0f4a96'], dark: ['#1757ac', '#cce3fd'] };
const PORZADKOWA = { light: ['#84b9f3', '#519ced', '#2370cd', '#1757ac', '#0e3d7e'],
                     dark: ['#1757ac', '#2370cd', '#338ced', '#6aabf1', '#9dc8f7'] };
const SUROWCE = { light: '#ffffff', dark: '#0f1224' };

const $ = (id) => document.getElementById(id);
const el = (tag, attrs = {}, tekst) => {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (tekst != null) e.textContent = tekst;
  return e;
};
const h = (tag, attrs = {}, ...dzieci) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === 'class') e.className = v; else if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v);
  }
  for (const d of dzieci) if (d != null) e.append(d instanceof Node ? d : document.createTextNode(String(d)));
  return e;
};
// ---------- język: ?lang=en tłumaczy interfejs i słowniki danych (dane/<książka>.en.json) ----------
const EN = new URLSearchParams(location.search).get('lang') === 'en';
const T = (pl, en) => (EN ? en : pl);
const cud = (s) => (EN ? `“${s}”` : `„${s}”`);
const lscen = (n) => (EN ? `${n} ${n === 1 ? 'scene' : 'scenes'}` : `${n} scen`);
let EPIZOD = 'postacie epizodyczne';
const fmt = (x, n = 2) => (x == null ? '–' : EN ? Number(x).toFixed(n) : Number(x).toFixed(n).replace('.', ','));
const znak = (x) => (x > 0 ? '+' : x < 0 ? '−' : '') + fmt(Math.abs(x));
const motyw = () => (document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light');

// ---------- kolory (interpolacja w OKLab) ----------
const hex2rgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const rgb2hex = (c) => '#' + c.map((v) => v.toString(16).padStart(2, '0')).join('');
const lin = (c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
const gam = (c) => Math.round(Math.max(0, Math.min(1, c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055)) * 255);
function doOklab(hx) {
  const [r, g, b] = hex2rgb(hx).map(lin);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
}
function zOklab([L, a, b]) {
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  return rgb2hex([gam(4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s),
    gam(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s), gam(-0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s)]);
}
const mieszaj = (a, b, t) => { const A = doOklab(a), B = doOklab(b); return zOklab(A.map((v, i) => v + (B[i] - v) * t)); };
const rozbiezna = (v) => { const [n, s, p] = ROZBIEZNA[motyw()]; return v < 0 ? mieszaj(s, n, Math.min(1, -v)) : mieszaj(s, p, Math.min(1, v)); };
const sekwencyjna = (v) => { const [a, b] = SEKWENCYJNA[motyw()]; return mieszaj(a, b, Math.max(0, Math.min(1, v))); };
function luminancja(hx) { const [r, g, b] = hex2rgb(hx).map(lin); return 0.2126 * r + 0.7152 * g + 0.0722 * b; }
function kontrast(a, b) { const [x, y] = [luminancja(a), luminancja(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); }

// ---------- stan ----------
const S = {
  widok: 'rozdzialy', rozdzial: null, osY: 'miejsca', kolor: 'postac', ile: 12, dlugosc: false,
  tabela: false, przypiete: new Set(), najechana: null, panel: null,
};
let D = null;                 // dane z potoku
const AGG = new Map();        // id rozdziału → Map(postać → zagregowany punkt)
const SCENA = new Map();      // id sceny → scena
const ROZDZIAL = new Map();   // id rozdziału → rozdział

// ---------- przygotowanie danych ----------
function krotka(n) {
  const s = n.split(' ');
  return s.length >= 2 && /^[A-ZĄĆĘŁŃÓŚŹŻ]/.test(s[0]) && s[0].length > 2 ? s[0][0] + '. ' + s.slice(1).join(' ') : n;
}

function przygotuj() {
  D.postacie.forEach((p, i) => { p.i = i; p.krotka = krotka(p.nazwa); });
  for (const s of D.sceny) SCENA.set(s.id, s);
  for (const r of D.rozdzialy) {
    ROZDZIAL.set(r.id, r);
    r.pamietnik = r.pamietnik ?? /Pamiętnik/.test(r.tytul);
    const m = new Map();
    const dlRozdzialu = r.sceny.reduce((a, sid) => a + SCENA.get(sid).do - SCENA.get(sid).od + 1, 0);
    for (const sid of r.sceny) {
      const s = SCENA.get(sid);
      const dl = s.do - s.od + 1;
      for (const e of s.postacie) {
        let a = m.get(e.p);
        if (!a) { a = { w: 0, wMax: 0, nSum: 0, wSum: 0, miejsca: new Map(), sceny: [], naj: null }; m.set(e.p, a); }
        // ważność w rozdziale = średnia ważność ze scen ważona ich długością (nieobecność = 0)
        a.w += (e.w * dl) / dlRozdzialu;
        a.wMax = Math.max(a.wMax, e.w);
        a.nSum += e.n * (e.w + 0.05); a.wSum += e.w + 0.05;
        a.miejsca.set(s.miejsce, (a.miejsca.get(s.miejsce) || 0) + dl * (e.w + 0.05));
        a.sceny.push(s.id);
        if (!a.naj || e.w > a.naj.e.w) a.naj = { s, e };
      }
    }
    for (const [p, a] of m) {
      a.n = a.nSum / a.wSum;
      a.m = [...a.miejsca.entries()].sort((x, y) => y[1] - x[1])[0][0];
      a.cechy = D.cechy.map((c) => {
        const w = a.sceny.map((sid) => c.wyniki[sid]?.[p]).filter((v) => v != null);
        return w.length ? w.reduce((x, y) => x + y, 0) / w.length : null;
      });
    }
    AGG.set(r.id, m);
  }
}

// ---------- kolumny i punkty ----------
function kolumny() {
  if (S.widok === 'rozdzialy') {
    return D.rozdzialy.map((r) => {
      const punkty = new Map();
      for (const [p, a] of AGG.get(r.id)) {
        punkty.set(p, { w: a.w, n: a.n, m: a.m, cechy: a.cechy, e: a.naj.e.e, c: a.naj.e.c, x: a.naj.e.x, scena: a.naj.s });
      }
      return { klucz: r.id, typ: 'rozdzial', obj: r, etykieta: r.rzym, waga: r.znaki, punkty, nastroj: r.nastroj };
    });
  }
  const r = ROZDZIAL.get(S.rozdzial);
  return r.sceny.map((sid) => {
    const s = SCENA.get(sid);
    const punkty = new Map();
    for (const e of s.postacie) {
      punkty.set(e.p, { w: e.w, n: e.n, m: s.miejsce, cechy: D.cechy.map((c) => c.wyniki[sid]?.[e.p] ?? null),
        e: e.e, c: e.c, x: e.x, scena: s });
    }
    return { klucz: sid, typ: 'scena', obj: s, etykieta: String(s.nr), waga: s.znaki, punkty, nastroj: s.nastroj };
  });
}

// ---------- kolory wstęg ----------
function kolorGrupy(g) {
  if (g === EPIZOD) return SZARY[motyw()];
  const i = D.grupy.filter((x) => x !== EPIZOD).indexOf(g);
  return i >= 0 && i < PALETA.light.length ? PALETA[motyw()][i] : SZARY[motyw()];
}
function kolorModelu(p) {
  const k = D.postacie[p].kolor;
  if (!k) return SZARY[motyw()];
  const tlo = SUROWCE[motyw()];
  return kontrast(k, tlo) >= 1.8 ? k : mieszaj(k, motyw() === 'dark' ? '#ffffff' : '#000000', 0.35);
}
function kategoria() { return S.kolor.startsWith('kategoria:') ? D.kategorie[+S.kolor.split(':')[1]] : null; }
function kolorKategorii(kat, wartosc) {
  const i = kat.wartosci.indexOf(wartosc);
  if (i < 0) return SZARY[motyw()];
  if (kat.porzadkowa) {
    const r = PORZADKOWA[motyw()];
    return r[Math.round((i / Math.max(1, kat.wartosci.length - 1)) * (r.length - 1))];
  }
  return PALETA[motyw()][i] || SZARY[motyw()];
}
/** Kolor stały dla postaci albo null, gdy kolor zależy od punktu (ważność, nastrój).
    Tryb „postać”: siedem najczęstszych postaci w całej powieści ma własne barwy (stałe, filtr ich nie zmienia). */
function kolorPostaci(p) {
  if (S.kolor === 'postac') return p < PALETA.light.length ? PALETA[motyw()][p] : SZARY[motyw()];
  if (S.kolor === 'grupa') return kolorGrupy(D.postacie[p].grupa);
  if (S.kolor === 'model') return kolorModelu(p);
  const kat = kategoria();
  if (kat) return kolorKategorii(kat, kat.przypisania[p]?.w);
  return null;
}
function kolorPunktu(p, pt) {
  if (S.kolor === 'waznosc') return sekwencyjna(pt.w);
  if (S.kolor === 'nastroj') return rozbiezna(pt.n);
  return kolorPostaci(p);
}

// ---------- układ ----------
function szerokosci(kol, dostepna) {
  const min = S.widok === 'rozdzialy' ? (S.dlugosc ? 14 : 36) : 72;
  if (!S.dlugosc) {
    const w = Math.max(min, dostepna / kol.length);
    return kol.map(() => w);
  }
  const suma = kol.reduce((a, k) => a + k.waga, 0);
  const skala = Math.max(dostepna, kol.length * min * 2) / suma;
  return kol.map((k) => Math.max(min, k.waga * skala));
}

function uklad(kol, widoczne, wysokosc) {
  const H = Math.max(120, wysokosc - GORA - DOL);
  const pozycje = kol.map(() => new Map()); // kolumna → Map(postać → {y, t})
  const os = { etykiety: [], linie: [] };
  let wys = H;
  const wid = new Set(widoczne);

  if (S.osY === 'miejsca') {
    const licz = new Map();
    kol.forEach((k) => { for (const [p, pt] of k.punkty) if (wid.has(p)) licz.set(pt.m, (licz.get(pt.m) || 0) + 1); });
    const odstep = 10;
    // kolejność kandydatów na wiersze: liczba scen w tym miejscu w całej powieści
    const wgCzestosci = [...licz.keys()].sort((a, b) => D.miejsca[b].sceny - D.miejsca[a].sceny || licz.get(b) - licz.get(a));
    // Tyle wierszy, ile się zmieści: najrzadsze miejsca idą do „inne miejsca”, aż wstęga ma ≥ 5 px.
    let glowne, inne, wierszy, stos, slot, wiersz;
    for (let n = Math.min(MAKS_MIEJSC, wgCzestosci.length); n >= 1; n--) {
      glowne = wgCzestosci.slice(0, n).sort((a, b) => D.miejsca[a].pierwsza - D.miejsca[b].pierwsza);
      inne = wgCzestosci.length > n;
      wierszy = glowne.length + (inne ? 1 : 0);
      const indeks = new Map(glowne.map((m, i) => [m, i]));
      wiersz = (m) => (indeks.has(m) ? indeks.get(m) : glowne.length);
      stos = new Array(wierszy).fill(1);
      kol.forEach((k) => {
        const c = new Array(wierszy).fill(0);
        for (const [p, pt] of k.punkty) if (wid.has(p)) c[wiersz(pt.m)]++;
        c.forEach((v, i) => { stos[i] = Math.max(stos[i], v); });
      });
      slot = Math.min(S.widok === 'sceny' ? 26 : 16, (H - wierszy * odstep) / stos.reduce((a, b) => a + b, 0));
      if (slot >= 5 || n <= 6) break;
    }
    slot = Math.max(4, slot);
    const gora = [];
    let y = GORA;
    for (let i = 0; i < wierszy; i++) { gora.push(y); y += stos[i] * slot + odstep; }
    wys = y - GORA;
    kol.forEach((k, ki) => {
      const zaj = new Array(wierszy).fill(0);
      const obecne = [...k.punkty.keys()].filter((p) => wid.has(p)).sort((a, b) => a - b);
      for (const p of obecne) {
        const pt = k.punkty.get(p);
        const w = wiersz(pt.m);
        pozycje[ki].set(p, { y: gora[w] + odstep / 2 + (zaj[w] + 0.5) * slot, t: grubosc(pt.w, slot - 2) });
        zaj[w]++;
      }
    });
    for (let i = 0; i < wierszy; i++) {
      const nazwa = i < glowne.length ? D.miejsca[glowne[i]].nazwa : T('inne miejsca', 'other places');
      os.etykiety.push({ y: gora[i] + (stos[i] * slot + odstep) / 2, tekst: nazwa, miejsce: i < glowne.length ? glowne[i] : null });
      if (i > 0) os.linie.push(gora[i] - 1);
    }
  } else if (S.osY === 'postacie') {
    const kolejnosc = [...widoczne].sort((a, b) => {
      const ga = D.grupy.indexOf(D.postacie[a].grupa), gb = D.grupy.indexOf(D.postacie[b].grupa);
      return ga - gb || a - b;
    });
    const tor = Math.max(10, Math.min(24, H / kolejnosc.length));
    wys = tor * kolejnosc.length;
    let poprzedniaGrupa = null;
    kolejnosc.forEach((p, i) => {
      const y = GORA + (i + 0.5) * tor;
      os.etykiety.push({ y, tekst: D.postacie[p].nazwa, postac: p });
      if (D.postacie[p].grupa !== poprzedniaGrupa && i > 0) os.linie.push(GORA + i * tor);
      poprzedniaGrupa = D.postacie[p].grupa;
      kol.forEach((k, ki) => { const pt = k.punkty.get(p); if (pt) pozycje[ki].set(p, { y, t: grubosc(pt.w, tor - 3) }); });
    });
  } else if (S.osY === 'nastroj') {
    kol.forEach((k, ki) => {
      for (const [p, pt] of k.punkty) if (wid.has(p)) pozycje[ki].set(p, { y: GORA + 6 + (1 - (pt.n + 1) / 2) * (H - 12), t: grubosc(pt.w, 9) });
    });
    os.etykiety.push({ y: GORA + 6, tekst: T('pozytywny (+1)', 'positive (+1)') }, { y: GORA + H / 2, tekst: T('neutralny (0)', 'neutral (0)') }, { y: GORA + H - 6, tekst: T('negatywny (−1)', 'negative (−1)') });
    os.linie.push(GORA + H / 2);
  } else {
    // ranking: ważność albo cecha
    const cecha = S.osY.startsWith('cecha:') ? +S.osY.split(':')[1] : null;
    const wartosc = (pt) => (cecha == null ? pt.w : pt.cechy[cecha]);
    let maks = 1;
    kol.forEach((k) => { maks = Math.max(maks, [...k.punkty].filter(([p, pt]) => wid.has(p) && wartosc(pt) != null).length); });
    const slot = Math.max(10, Math.min(72, H / maks));
    wys = slot * maks;
    kol.forEach((k, ki) => {
      const obecne = [...k.punkty].filter(([p, pt]) => wid.has(p) && wartosc(pt) != null)
        .sort((a, b) => wartosc(b[1]) - wartosc(a[1]) || a[0] - b[0]);
      obecne.forEach(([p, pt], i) => pozycje[ki].set(p, { y: GORA + (i + 0.5) * slot, t: grubosc(pt.w, slot - 3), wartosc: wartosc(pt) }));
    });
    const nazwa = cecha == null ? T('ważność', 'importance') : D.cechy[cecha].nazwa;
    os.etykiety.push({ y: GORA + slot / 2, tekst: T(`1. najwyżej: ${nazwa}`, `1. highest: ${nazwa}`) });
    if (maks > 2) os.etykiety.push({ y: GORA + (maks - 0.5) * slot, tekst: T(`${maks}. najniżej`, `${maks}. lowest`) });
  }
  return { pozycje, os, wys };
}

// ---------- odcinki wstęgi ----------
/* Wstęga to linia środkowa rysowana obrysem: grubość liczy się prostopadle do kierunku,
   więc strome przejście między odległymi wierszami jest tak samo grube jak poziomy odcinek.
   Każdy odcinek ma własną grubość: plateau w kolumnie = ważność w tej kolumnie,
   przejście = średnia z dwóch kolumn. */
function odcinki(pts) {
  const wynik = [];
  pts.forEach((b, i) => {
    if (i > 0) {
      const a = pts[i - 1];
      const x0 = a.x + a.h, x1 = b.x - b.h, mx = (x0 + x1) / 2;
      wynik.push({ d: `M${x0},${a.y}C${mx},${a.y} ${mx},${b.y} ${x1},${b.y}`, t: (a.t + b.t) / 2 });
    }
    wynik.push({ d: `M${b.x - b.h},${b.y}L${b.x + b.h},${b.y}`, t: b.t });
  });
  return wynik;
}
const linia_srodka = (pts) => odcinki(pts).map((o) => o.d).join('');

// ---------- rysowanie ----------
let KOL = [], X = [], SZER = [], UKL = null, WIDOCZNE = [], ZAKRES_PASKA = 1;

function rysuj() {
  if (!D) return;
  const przew = $('przewijak');
  KOL = kolumny();
  WIDOCZNE = D.postacie.slice(0, S.ile).map((p) => p.i);
  SZER = szerokosci(KOL, Math.max(200, przew.clientWidth - OS_SZER - 4));
  X = [];
  let x = 0;
  SZER.forEach((w) => { X.push(x + w / 2); x += w; });
  const szer = x;
  UKL = uklad(KOL, WIDOCZNE, przew.clientHeight - 6);
  // skala paska nastroju: do największej wartości w widoku, zaokrąglonej w górę do 0,1
  ZAKRES_PASKA = Math.max(0.1, Math.ceil(Math.max(...KOL.map((k) => Math.abs(k.nastroj))) * 10 - 1e-9) / 10);
  const wysPlot = GORA + UKL.wys + DOL;

  const svg = $('plotno');
  svg.replaceChildren();
  svg.setAttribute('width', szer);
  svg.setAttribute('height', wysPlot);
  svg.setAttribute('viewBox', `0 0 ${szer} ${wysPlot}`);
  const defs = el('defs');
  svg.append(defs);

  // tła kolumn (cel kliknięcia i najechania)
  const gk = el('g');
  KOL.forEach((k, i) => {
    const g = el('g', { class: 'kolumna' + (S.panel && S.panel.klucz === k.klucz ? ' aktywna' : ''), tabindex: 0, role: 'button',
      'aria-label': k.typ === 'rozdzial' ? `${k.obj.tomNazwa}, ${T('rozdział', 'chapter')} ${k.obj.rzym}: ${k.obj.tytul}` : `${T('Scena', 'Scene')} ${k.obj.nr}: ${k.obj.tytul}` });
    g.append(el('rect', { class: 'tlo-kolumny', x: X[i] - SZER[i] / 2, y: 0, width: SZER[i], height: GORA + UKL.wys }));
    g.addEventListener('pointerenter', (ev) => dymekKolumny(k, ev));
    g.addEventListener('pointermove', przesunDymek);
    g.addEventListener('pointerleave', ukryjDymek);
    g.addEventListener('focus', () => { const r = g.getBoundingClientRect(); dymekKolumny(k, { clientX: r.right, clientY: r.top + 40 }); });
    g.addEventListener('blur', ukryjDymek);
    g.addEventListener('click', () => { ukryjDymek(); otworzKolumne(k); });
    g.addEventListener('keydown', (ev) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); otworzKolumne(k); } });
    gk.append(g);
  });
  svg.append(gk);

  // linie podziału osi pionowej
  for (const y of UKL.os.linie) svg.append(el('line', { class: 'siatka', x1: 0, x2: szer, y1: y, y2: y }));
  // granica tomów
  if (S.widok === 'rozdzialy') {
    KOL.forEach((k, i) => {
      if (i > 0 && k.obj.tom !== KOL[i - 1].obj.tom) {
        const xs = X[i] - SZER[i] / 2;
        svg.append(el('line', { class: 'linia-osi', x1: xs, x2: xs, y1: 0, y2: GORA + UKL.wys + 36 }));
      }
    });
  }

  // wstęgi
  const gw = el('g', { id: 'wstegi' });
  const podpisy = el('g');
  const zajete = [];
  let nrGrad = 0;
  for (const p of WIDOCZNE) {
    let bieg = [];
    const zamknij = () => {
      if (!bieg.length) return;
      const pts = bieg.map(({ ki, poz }) => ({ x: X[ki], y: poz.y, t: poz.t, h: Math.min(SZER[ki] * 0.2, 10), ki }));
      const g = el('g', { class: 'wstega', 'data-p': p });
      let kolor = kolorPostaci(p);
      if (!kolor && pts.length === 1) kolor = kolorPunktu(p, KOL[pts[0].ki].punkty.get(p));
      if (!kolor) {
        const id = `g${nrGrad++}`;
        const x0 = pts[0].x - pts[0].h, x1 = pts[pts.length - 1].x + pts[pts.length - 1].h;
        const gr = el('linearGradient', { id, gradientUnits: 'userSpaceOnUse', x1: x0, x2: x1, y1: 0, y2: 0 });
        for (const pt of pts) {
          gr.append(el('stop', { offset: ((pt.x - x0) / (x1 - x0)).toFixed(4), 'stop-color': kolorPunktu(p, KOL[pt.ki].punkty.get(p)) }));
        }
        defs.append(gr);
        kolor = `url(#${id})`;
      }
      const od = odcinki(pts);
      // pierścień w kolorze tła oddziela wstęgę od tych, które przecina
      for (const o of od) g.append(el('path', { class: 'pierscien', d: o.d, 'stroke-width': o.t + 3 }));
      for (const o of od) g.append(el('path', { class: 'tusz', d: o.d, stroke: kolor, 'stroke-width': o.t }));
      const cel = el('path', { class: 'cel', d: linia_srodka(pts) });
      g.append(cel);
      cel.addEventListener('pointerenter', (ev) => { S.najechana = p; odswiezWyroznienie(); dymekPostaci(p, ev); });
      cel.addEventListener('pointermove', (ev) => dymekPostaci(p, ev));
      cel.addEventListener('pointerleave', () => { S.najechana = null; odswiezWyroznienie(); ukryjDymek(); });
      cel.addEventListener('click', (ev) => { ev.stopPropagation(); ukryjDymek(); otworzPostac(p); });
      gw.append(g);
      // podpis na początku biegu (bez nakładania się)
      if (S.osY !== 'postacie' && (pts.length >= 2 || p < 6)) {
        const tekst = D.postacie[p].krotka;
        const bx = pts[0].x - pts[0].h, by = pts[0].y - pts[0].t / 2 - 4, bw = tekst.length * 5.8 + 4;
        const pudlo = [bx, by - 10, bx + bw, by + 2];
        if (!zajete.some((q) => !(pudlo[2] < q[0] || pudlo[0] > q[2] || pudlo[3] < q[1] || pudlo[1] > q[3]))) {
          zajete.push(pudlo);
          podpisy.append(el('text', { class: 'podpis', x: bx, y: by, 'data-p': p }, tekst));
        }
      }
      bieg = [];
    };
    KOL.forEach((k, ki) => {
      const poz = UKL.pozycje[ki].get(p);
      if (poz) bieg.push({ ki, poz }); else zamknij();
    });
    zamknij();
  }
  svg.append(gw, podpisy);

  // pasek nastroju pod osią
  const yP = GORA + UKL.wys + 6;
  KOL.forEach((k, i) => {
    const r = el('rect', { class: 'pasek-komorka', x: X[i] - SZER[i] / 2 + 1, y: yP, width: Math.max(1, SZER[i] - 2), height: 10, rx: 2,
      fill: rozbiezna(k.nastroj / ZAKRES_PASKA) });
    r.addEventListener('pointerenter', (ev) => dymekKolumny(k, ev));
    r.addEventListener('pointermove', przesunDymek);
    r.addEventListener('pointerleave', ukryjDymek);
    r.addEventListener('click', () => { ukryjDymek(); otworzKolumne(k); });
    svg.append(r);
    if (SZER[i] >= 16 || i % 2 === 0) svg.append(el('text', { class: 'etykieta-rozdzialu', x: X[i], y: yP + 24 }, k.etykieta));
    if (k.typ === 'rozdzial' && k.obj.pamietnik) svg.append(el('circle', { class: 'znacznik-pamietnika', cx: X[i], cy: yP + 31, r: 2 }));
    if (k.typ === 'scena' && SZER[i] >= 90) {
      const t = k.obj.tytul.length > SZER[i] / 6 ? k.obj.tytul.slice(0, Math.floor(SZER[i] / 6) - 1) + '…' : k.obj.tytul;
      svg.append(el('text', { class: 'etykieta-rozdzialu', x: X[i], y: yP + 38 }, t));
    }
  });
  if (S.widok === 'rozdzialy') {
    KOL.forEach((k, i) => {
      if (i === 0 || k.obj.tom !== KOL[i - 1].obj.tom) svg.append(el('text', { class: 'etykieta-tomu', x: X[i] - SZER[i] / 2 + 3, y: yP + 46 }, k.obj.tomNazwa));
    });
  }

  rysujOs(wysPlot);
  odswiezWyroznienie();
  rysujLegendy();
  opisDlaCzytnika();
  if (S.tabela) rysujTabele();
}

function rysujOs(wysPlot) {
  const os = $('os');
  os.replaceChildren();
  os.setAttribute('width', OS_SZER);
  os.setAttribute('height', wysPlot);
  const maksZn = Math.floor((OS_SZER - 12) / 6.1);
  for (const e of UKL.os.etykiety) {
    const t = e.tekst.length > maksZn ? e.tekst.slice(0, maksZn - 1) + '…' : e.tekst;
    const tx = el('text', { class: 'etykieta-osi', x: OS_SZER - 8, y: e.y + 4, 'text-anchor': 'end' }, t);
    if (t !== e.tekst) tx.append(el('title', {}, e.tekst));
    if (e.miejsce != null) {
      tx.style.cursor = 'help';
      tx.addEventListener('pointerenter', (ev) => dymekMiejsca(e.miejsce, ev));
      tx.addEventListener('pointermove', przesunDymek);
      tx.addEventListener('pointerleave', ukryjDymek);
    }
    if (e.postac != null) {
      tx.style.cursor = 'pointer';
      tx.addEventListener('pointerenter', (ev) => { S.najechana = e.postac; odswiezWyroznienie(); dymekPostaci(e.postac, ev, true); });
      tx.addEventListener('pointerleave', () => { S.najechana = null; odswiezWyroznienie(); ukryjDymek(); });
      tx.addEventListener('click', () => otworzPostac(e.postac));
    }
    os.append(tx);
  }
  const yP = GORA + UKL.wys + 6;
  os.append(el('text', { class: 'etykieta-osi', x: OS_SZER - 8, y: yP + 9, 'text-anchor': 'end' },
    S.widok === 'rozdzialy' ? T('nastrój rozdziału', 'chapter mood') : T('nastrój sceny', 'scene mood')));
  os.append(el('text', { class: 'etykieta-osi', x: OS_SZER - 8, y: yP + 24, 'text-anchor': 'end' },
    S.widok === 'rozdzialy' ? T('rozdział', 'chapter') : T('scena', 'scene')));
}

function odswiezWyroznienie() {
  const svg = $('plotno');
  const aktywne = new Set(S.przypiete);
  if (S.najechana != null) aktywne.add(S.najechana);
  svg.classList.toggle('przygaszone', aktywne.size > 0);
  svg.querySelectorAll('[data-p]').forEach((e) => e.classList.toggle('wyrozniona', aktywne.has(+e.dataset.p)));
}

// ---------- dymki ----------
const dymek = $('dymek');
function pokazDymek(wezly, ev) {
  dymek.replaceChildren(...wezly);
  dymek.hidden = false;
  przesunDymek(ev);
}
function przesunDymek(ev) {
  if (dymek.hidden) return;
  const r = dymek.getBoundingClientRect();
  let x = ev.clientX + 14, y = ev.clientY + 14;
  if (x + r.width > innerWidth - 4) x = Math.max(4, ev.clientX - r.width - 14);
  if (y + r.height > innerHeight - 4) y = Math.max(4, ev.clientY - r.height - 14);
  dymek.style.left = x + 'px';
  dymek.style.top = y + 'px';
}
function ukryjDymek() { dymek.hidden = true; }
const linia = (kolor, ...tresc) => h('div', { class: 'wiersz' }, kolor ? Object.assign(h('span', { class: 'klucz' }), { style: `background:${kolor}` }) : null, h('span', {}, ...tresc));

function dymekKolumny(k, ev) {
  const o = k.obj;
  const w = [];
  if (k.typ === 'rozdzial') {
    w.push(h('div', { class: 'glowny' }, `${o.tomNazwa}, ${T('rozdział', 'chapter')} ${o.rzym}: ${cud(o.tytul)}`));
    w.push(h('div', {}, o.streszczenie));
    w.push(h('div', { class: 'maly' }, `${T('nastrój', 'mood')} ${znak(o.nastroj)} · ${T('konflikt', 'conflict')} ${fmt(o.konflikt)} · ${T('ważność', 'importance')} ${fmt(o.waznosc)} · ${lscen(o.sceny.length)}`));
    w.push(h('div', { class: 'maly' }, T('Kliknij, żeby zobaczyć szczegóły i sieć postaci.', 'Click to see details and the character network.')));
  } else {
    w.push(h('div', { class: 'glowny' }, `${T('Scena', 'Scene')} ${o.nr}: ${cud(o.tytul)}`));
    w.push(h('div', { class: 'maly' }, D.miejsca[o.miejsce].nazwa));
    w.push(h('div', {}, o.streszczenie));
    for (const e of o.postacie.slice(0, 5)) {
      w.push(linia(kolorPunktu(e.p, e), h('b', {}, D.postacie[e.p].nazwa), ` — ${e.e}`));
    }
  }
  pokazDymek(w, ev);
}

function dymekPostaci(p, ev, bezKolumny = false) {
  const P = D.postacie[p];
  const w = [h('div', { class: 'glowny' }, P.nazwa), h('div', { class: 'maly' }, `${P.grupa} · ${T(`${P.sceny} scen w ${P.rozdzialy} rozdziałach`, `${P.sceny} scenes in ${P.rozdzialy} chapters`)}`)];
  let ki = -1;
  if (!bezKolumny) {
    const sx = $('plotno').getBoundingClientRect().left;
    const x = ev.clientX - sx;
    let best = Infinity;
    KOL.forEach((k, i) => { if (k.punkty.has(p) && Math.abs(X[i] - x) < best) { best = Math.abs(X[i] - x); ki = i; } });
  }
  if (ki >= 0) {
    const k = KOL[ki], pt = k.punkty.get(p);
    w.push(h('div', { class: 'maly' }, k.typ === 'rozdzial' ? `${T('Rozdział', 'Chapter')} ${k.obj.rzym}: ${cud(k.obj.tytul)}` : `${T('Scena', 'Scene')} ${k.obj.nr}: ${cud(k.obj.tytul)}`));
    w.push(linia(kolorPunktu(p, pt), `${k.typ === 'rozdzial' ? T('ważność w rozdziale', 'importance in chapter') : T('ważność', 'importance')} ${fmt(pt.w)} · ${T('nastrój', 'mood')} ${znak(pt.n)} · ${D.miejsca[pt.m].nazwa}`));
    const poz = UKL.pozycje[ki].get(p);
    if (poz && poz.wartosc != null && S.osY.startsWith('cecha:')) w.push(h('div', {}, `${D.cechy[+S.osY.split(':')[1]].nazwa}: ${fmt(poz.wartosc)}`));
    w.push(h('div', {}, pt.e));
    w.push(pt.c ? h('div', { class: 'cytat' }, cud(pt.c)) : h('div', { class: 'zastepstwo' }, pt.x));
  } else {
    w.push(h('div', {}, P.opis));
    if (P.cytat) w.push(h('div', { class: 'cytat' }, cud(P.cytat)));
  }
  const dlaczego = powodKoloru(p);
  if (dlaczego) w.push(h('div', { class: 'maly' }, dlaczego));
  pokazDymek(w, ev);
}

function powodKoloru(p) {
  if (S.kolor === 'model' && D.postacie[p].kolorDlaczego) return `${T('Kolor od modelu', 'Color chosen by the model')}: ${D.postacie[p].kolorDlaczego}`;
  const kat = kategoria();
  if (kat) { const a = kat.przypisania[p]; return a ? `${kat.nazwa}: ${a.w}. ${a.d}` : `${kat.nazwa}: ${T('brak oceny', 'not rated')}`; }
  return null;
}

function dymekMiejsca(m, ev) {
  const M = D.miejsca[m];
  const w = [h('div', { class: 'glowny' }, M.nazwa), h('div', { class: 'maly' }, lscen(M.sceny)), h('div', {}, M.opis)];
  if (M.cytat) w.push(h('div', { class: 'cytat' }, cud(M.cytat)));
  if (M.warianty.length) w.push(h('div', { class: 'maly' }, T('Też jako: ', 'Also called: ') + M.warianty.slice(0, 6).join(', ') + (M.warianty.length > 6 ? '…' : '')));
  pokazDymek(w, ev);
}

// ---------- legendy ----------
function przyciskPostaci(p, kolor) {
  const b = h('button', { type: 'button', 'aria-pressed': S.przypiete.has(p) ? 'true' : 'false', title: T('Wyróżnij wstęgę', 'Highlight ribbon') },
    kolor ? Object.assign(h('span', { class: 'znak' }), { style: `background:${kolor}` }) : null, D.postacie[p].nazwa);
  b.addEventListener('click', () => { S.przypiete.has(p) ? S.przypiete.delete(p) : S.przypiete.add(p); rysujLegendy(); odswiezWyroznienie(); });
  b.addEventListener('pointerenter', () => { S.najechana = p; odswiezWyroznienie(); });
  b.addEventListener('pointerleave', () => { S.najechana = null; odswiezWyroznienie(); });
  return h('li', {}, b);
}

function skalaCss(f, n = 11) {
  return `linear-gradient(90deg, ${Array.from({ length: n }, (_, i) => f(i / (n - 1))).join(', ')})`;
}

function rysujLegendy() {
  const L = $('legendy');
  L.replaceChildren();
  const kolorLeg = h('ul', { class: 'legenda' }, h('li', { class: 'tytul-legendy' }, T('Kolor:', 'Color:')));
  if (S.kolor === 'postac') {
    kolorLeg.append(h('li', {}, T('siedem najczęstszych postaci ma własne barwy (jak w liście poniżej), pozostałe są szare', 'the seven most frequent characters have their own colors (see the list below); the rest are gray')));
  } else if (S.kolor === 'grupa') {
    const grupy = [...new Set(WIDOCZNE.map((p) => D.postacie[p].grupa))].sort((a, b) => D.grupy.indexOf(a) - D.grupy.indexOf(b));
    const szare = [];
    for (const g of grupy) {
      if (kolorGrupy(g) === SZARY[motyw()]) { szare.push(g); continue; }
      kolorLeg.append(h('li', {}, Object.assign(h('span', { class: 'znak' }), { style: `background:${kolorGrupy(g)}` }), ' ' + g));
    }
    if (szare.length) kolorLeg.append(h('li', {}, Object.assign(h('span', { class: 'znak' }), { style: `background:${SZARY[motyw()]}` }), ' ' + szare.join(', ')));
  } else if (S.kolor === 'model') {
    kolorLeg.append(h('li', {}, T('każdej postaci kolor wybrał model; najedź na wstęgę, żeby zobaczyć dlaczego (kolory niesprawdzone pod kątem daltonizmu)', 'the model chose a color for each character; hover over a ribbon to see why (colors not checked for color blindness)')));
  } else if (S.kolor === 'waznosc') {
    kolorLeg.append(h('li', {}, T('ważność (w rozdziale albo w scenie): 0', 'importance (in chapter or scene): 0'), Object.assign(h('span', { class: 'skala' }), { style: `background:${skalaCss(sekwencyjna)}` }), '1'));
  } else if (S.kolor === 'nastroj') {
    kolorLeg.append(h('li', {}, T('nastrój postaci: −1', 'character mood: −1'), Object.assign(h('span', { class: 'skala' }), { style: `background:${skalaCss((t) => rozbiezna(t * 2 - 1))}` }), '+1'));
  } else {
    const kat = kategoria();
    kolorLeg.append(h('li', { class: 'tytul-legendy' }, kat.nazwa + ':'));
    for (const v of kat.wartosci) kolorLeg.append(h('li', {}, Object.assign(h('span', { class: 'znak' }), { style: `background:${kolorKategorii(kat, v)}` }), ' ' + v));
  }
  const postacie = h('ul', { class: 'legenda' }, h('li', { class: 'tytul-legendy' }, T('Postacie:', 'Characters:')));
  for (const p of WIDOCZNE) postacie.append(przyciskPostaci(p, kolorPostaci(p)));
  const pasek = h('ul', { class: 'legenda' },
    h('li', { class: 'tytul-legendy' }, T('Pasek pod osią:', 'Band below the axis:')),
    h('li', {}, `${T('nastrój', 'mood')} ${znak(-ZAKRES_PASKA)}`, Object.assign(h('span', { class: 'skala' }), { style: `background:${skalaCss((t) => rozbiezna(t * 2 - 1))}` }), znak(ZAKRES_PASKA)),
    S.widok === 'rozdzialy' ? h('li', {}, T('· kropka pod numerem: rozdział „Pamiętnik starego subiekta”', '· dot under the number: a chapter of the old shop assistant’s diary')) : null,
    h('li', {}, T('· grubość wstęgi: ważność postaci', '· ribbon width: character importance')));
  L.append(kolorLeg, postacie, pasek);
}

// ---------- panel szczegółów ----------
function otworzPanel(klucz, budujOpis, rozdzialTekstu) {
  S.panel = { klucz, budujOpis, rozdzialTekstu, zakladka: 'opis' };
  $('panel').hidden = false;
  document.querySelector('.scena-wykresu').classList.add('z-panelem');
  pokazZakladke('opis');
  document.querySelectorAll('.kolumna').forEach((g, i) => g.classList.toggle('aktywna', KOL[i] && KOL[i].klucz === klucz));
}
function pokazZakladke(z) {
  S.panel.zakladka = z;
  $('z-opis').setAttribute('aria-selected', z === 'opis');
  $('z-tekst').setAttribute('aria-selected', z === 'tekst');
  $('z-tekst').hidden = !S.panel.rozdzialTekstu;
  const t = $('panel-tresc');
  t.replaceChildren();
  t.scrollTop = 0;
  if (z === 'opis') S.panel.budujOpis(t); else budujTekst(t, S.panel.rozdzialTekstu);
}
function zamknijPanel() {
  $('panel').hidden = true;
  document.querySelector('.scena-wykresu').classList.remove('z-panelem');
  S.panel = null;
  document.querySelectorAll('.kolumna.aktywna').forEach((g) => g.classList.remove('aktywna'));
}

function otworzKolumne(k) {
  if (k.typ === 'rozdzial') otworzRozdzial(k.obj.id); else otworzScene(k.obj.id);
}

function miernik(etykieta, v, dwustronny = false) {
  const m = h('div', { class: 'miernik' + (dwustronny ? ' dwustronny' : '') });
  const s = h('span');
  if (dwustronny) {
    const lewo = 50 + Math.min(0, v) * 50, szer = Math.abs(v) * 50;
    s.style.left = lewo + '%'; s.style.width = szer + '%'; s.style.background = rozbiezna(v);
  } else { s.style.left = '0'; s.style.width = v * 100 + '%'; }
  m.append(s);
  return [h('span', {}, etykieta), m, h('span', { class: 'meta' }, dwustronny ? znak(v) : fmt(v))];
}

function otworzRozdzial(id) {
  const r = ROZDZIAL.get(id);
  otworzPanel(id, (t) => {
    const idx = D.rozdzialy.indexOf(r);
    const nav = h('div', { class: 'nawigacja' },
      h('button', { type: 'button', onclick: () => otworzRozdzial(D.rozdzialy[idx - 1].id), ...(idx === 0 ? { disabled: '' } : {}) }, T('← poprzedni', '← previous')),
      h('button', { type: 'button', onclick: () => { pokazSceny(id); if (innerWidth < 900) zamknijPanel(); } }, T('Sceny na wykresie', 'Scenes on the chart')),
      h('button', { type: 'button', onclick: () => otworzRozdzial(D.rozdzialy[idx + 1].id), ...(idx === D.rozdzialy.length - 1 ? { disabled: '' } : {}) }, T('następny →', 'next →')));
    t.append(nav, h('div', { class: 'meta' }, `${r.tomNazwa}, ${T('rozdział', 'chapter')} ${r.rzym} · ${r.akapity} ${T('akapitów', 'paragraphs')} · ${lscen(r.sceny.length)}`),
      h('h2', {}, r.tytul), h('p', {}, r.streszczenie),
      h('div', { class: 'oceny' }, ...miernik(T('ważność', 'importance'), r.waznosc), ...miernik(T('konflikt', 'conflict'), r.konflikt), ...miernik(T('nastrój', 'mood'), r.nastroj, true)));
    t.append(h('h3', {}, T('Sieć postaci w rozdziale', 'Character network in the chapter')), siecPostaci(r));
    t.append(h('h3', {}, T('Miejsca', 'Places')), wykresMiejsc(r));
    const lista = h('div', { class: 'sceny-lista' });
    for (const sid of r.sceny) {
      const s = SCENA.get(sid);
      lista.append(h('button', { type: 'button', onclick: () => { pokazSceny(id); otworzScene(sid); } }, `${s.nr}. ${s.tytul} — ${D.miejsca[s.miejsce].nazwa}`));
    }
    t.append(h('h3', {}, T('Sceny', 'Scenes')), lista);
  }, id);
}

function otworzScene(sid, odpowiedz) {
  const s = SCENA.get(sid);
  const r = ROZDZIAL.get(s.r);
  otworzPanel(sid, (t) => {
    const nav = h('div', { class: 'nawigacja' },
      h('button', { type: 'button', onclick: () => otworzRozdzial(r.id) }, `← ${T('rozdział', 'chapter')} ${r.rzym}`));
    t.append(nav);
    if (odpowiedz) t.append(h('div', { class: 'uwaga odpowiedz-modelu' }, h('b', {}, `${T('Pytanie', 'Question')}: ${odpowiedz.pytanie}`), h('br'), odpowiedz.odpowiedz));
    t.append(h('div', { class: 'meta' }, `${T('Rozdział', 'Chapter')} ${r.rzym}, ${T('scena', 'scene')} ${s.nr} · ${T('akapity', 'paragraphs')} ${s.od}–${s.do} · ${D.miejsca[s.miejsce].nazwa}`),
      h('h2', {}, s.tytul), h('p', {}, s.streszczenie),
      h('div', { class: 'oceny' }, ...miernik(T('ważność', 'importance'), s.waznosc), ...miernik(T('konflikt', 'conflict'), s.konflikt), ...miernik(T('nastrój', 'mood'), s.nastroj, true)));
    if (s.nr > 1) t.append(h('p', { class: 'meta' }, `${T('Dlaczego tu nowa scena', 'Why a new scene starts here')}${s.granica ? ` (${s.granica})` : ''}: ${s.powod}`));
    t.append(h('h3', {}, T('Postacie według ważności', 'Characters by importance')));
    const ul = h('ul', { class: 'lista' });
    s.postacie.forEach((e, i) => {
      const li = h('li', {}, h('span', { class: 'nazwa' }, D.postacie[e.p].nazwa), h('span', { class: 'meta' }, ` · ${T('ważność', 'importance')} ${fmt(e.w)} · ${T('nastrój', 'mood')} ${znak(e.n)}`),
        h('div', {}, e.e), e.c ? h('div', { class: 'cytat' }, cud(e.c)) : h('div', { class: 'zastepstwo' }, e.x));
      li.style.borderLeftColor = kolorPunktu(e.p, e);
      if (i === 0 && s.glownaDlaczego) li.append(h('div', { class: 'meta' }, `${T('Najważniejsza, bo', 'Most important because')}: ${s.glownaDlaczego}`));
      ul.append(li);
    });
    t.append(ul, h('h3', {}, T('Motywy', 'Themes')));
    const um = h('ul', { class: 'lista' });
    for (const m of s.motywy) {
      um.append(h('li', {}, h('span', { class: 'nazwa' }, D.motywy[m.m].nazwa), h('span', { class: 'meta' }, ` · ${fmt(m.w)}`),
        m.c ? h('div', { class: 'cytat' }, cud(m.c)) : h('div', { class: 'zastepstwo' }, m.x)));
    }
    t.append(um);
  }, r.id);
}

function otworzPostac(p) {
  const P = D.postacie[p];
  otworzPanel('p' + p, (t) => {
    t.append(h('div', { class: 'meta' }, `${P.grupa} · ${T(`${P.sceny} scen w ${P.rozdzialy} rozdziałach`, `${P.sceny} scenes in ${P.rozdzialy} chapters`)}`), h('h2', {}, P.nazwa), h('p', {}, P.opis));
    if (P.cytat) t.append(h('p', { class: 'cytat' }, cud(P.cytat)));
    const dl = powodKoloru(p);
    if (dl) t.append(h('p', { class: 'meta' }, dl));
    if (P.warianty.length) t.append(h('p', { class: 'meta' }, T('Model nazywał tę postać także: ', 'The model also called this character: ') + P.warianty.join(', ')));
    t.append(h('h3', {}, T('Rozdziały', 'Chapters')));
    const lista = h('div', { class: 'sceny-lista' });
    for (const r of D.rozdzialy) {
      const a = AGG.get(r.id).get(p);
      if (a) lista.append(h('button', { type: 'button', onclick: () => otworzRozdzial(r.id) }, `${r.rzym}. ${r.tytul} — ${a.naj.e.e}`));
    }
    t.append(lista);
    const b = h('button', { type: 'button', onclick: () => { S.przypiete.add(p); rysujLegendy(); odswiezWyroznienie(); } }, T('Wyróżnij wstęgę', 'Highlight ribbon'));
    t.append(h('p', {}, b));
  }, null);
}

function siecPostaci(r) {
  const licz = new Map(), pary = new Map();
  for (const sid of r.sceny) {
    const ps = SCENA.get(sid).postacie.map((e) => e.p);
    ps.forEach((p) => licz.set(p, (licz.get(p) || 0) + 1));
    for (let i = 0; i < ps.length; i++) for (let j = i + 1; j < ps.length; j++) {
      const k = Math.min(ps[i], ps[j]) + '-' + Math.max(ps[i], ps[j]);
      pary.set(k, (pary.get(k) || 0) + 1);
    }
  }
  const wezly = [...licz.keys()].sort((a, b) => licz.get(b) - licz.get(a) || a - b).slice(0, 14)
    .sort((a, b) => D.grupy.indexOf(D.postacie[a].grupa) - D.grupy.indexOf(D.postacie[b].grupa) || a - b);
  const W = 400, H = 280, cx = W / 2, cy = H / 2, R = Math.min(W, H) / 2 - 48;
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, width: '100%', role: 'img', 'aria-label': T('Sieć postaci w rozdziale', 'Character network in the chapter') });
  const poz = new Map();
  wezly.forEach((p, i) => { const a = -Math.PI / 2 + (2 * Math.PI * i) / wezly.length; poz.set(p, [cx + R * Math.cos(a), cy + R * Math.sin(a), a]); });
  const relacje = new Map(r.relacje.map((x) => [Math.min(x.a, x.b) + '-' + Math.max(x.a, x.b), x.opis]));
  const maks = Math.max(1, ...pary.values());
  for (const [k, n] of pary) {
    const [a, b] = k.split('-').map(Number);
    if (!poz.has(a) || !poz.has(b)) continue;
    const [x1, y1] = poz.get(a), [x2, y2] = poz.get(b);
    const linia = el('line', { x1, y1, x2, y2, stroke: 'var(--os)', 'stroke-width': 1 + (n / maks) * 4, 'stroke-linecap': 'round' });
    const cel = el('line', { x1, y1, x2, y2, stroke: 'transparent', 'stroke-width': 12 });
    cel.addEventListener('pointerenter', (ev) => {
      linia.setAttribute('stroke', 'var(--akcent)');
      pokazDymek([h('div', { class: 'glowny' }, `${D.postacie[a].nazwa} ${T('i', 'and')} ${D.postacie[b].nazwa}`),
        h('div', { class: 'maly' }, T(`razem w ${n} ${n === 1 ? 'scenie' : 'scenach'}`, `together in ${lscen(n)}`)), relacje.has(k) ? h('div', {}, relacje.get(k)) : null], ev);
    });
    cel.addEventListener('pointermove', przesunDymek);
    cel.addEventListener('pointerleave', () => { linia.setAttribute('stroke', 'var(--os)'); ukryjDymek(); });
    svg.append(linia, cel);
  }
  const maksL = Math.max(...wezly.map((p) => licz.get(p)));
  for (const p of wezly) {
    const [x, y, a] = poz.get(p);
    const rr = 4 + 6 * (licz.get(p) / maksL);
    const c = el('circle', { cx: x, cy: y, r: rr, fill: kolorGrupy(D.postacie[p].grupa), stroke: 'var(--tlo)', 'stroke-width': 2 });
    const kot = Math.cos(a) >= 0 ? 'start' : 'end';
    const t = el('text', { x: x + Math.cos(a) * (rr + 4), y: y + Math.sin(a) * (rr + 4) + 4, 'text-anchor': Math.abs(Math.cos(a)) < 0.2 ? 'middle' : kot }, D.postacie[p].krotka);
    const pokaz = (ev) => {
      const sc = r.sceny.map((sid) => SCENA.get(sid)).filter((s) => s.postacie.some((e) => e.p === p));
      const e = sc.map((s) => s.postacie.find((x) => x.p === p)).sort((x, y) => y.w - x.w)[0];
      pokazDymek([h('div', { class: 'glowny' }, D.postacie[p].nazwa), h('div', { class: 'maly' }, T(`${licz.get(p)} scen w rozdziale`, `${lscen(licz.get(p))} in the chapter`)), h('div', {}, e.x)], ev);
    };
    c.addEventListener('pointerenter', pokaz);
    c.addEventListener('pointermove', przesunDymek);
    c.addEventListener('pointerleave', ukryjDymek);
    svg.append(c, t);
  }
  const opis = h('p', { class: 'meta' }, T('Węzeł: postać (wielkość = liczba scen). Krawędź: wspólne sceny (grubość = ich liczba). Najedź na krawędź, żeby przeczytać, co łączy postacie.', 'Node: character (size = number of scenes). Edge: shared scenes (width = their number). Hover over an edge to read what connects the characters.'));
  return h('div', {}, svg, opis);
}

function wykresMiejsc(r) {
  const m = new Map();
  for (const sid of r.sceny) { const s = SCENA.get(sid); m.set(s.miejsce, (m.get(s.miejsce) || 0) + (s.do - s.od + 1)); }
  const wiersze = [...m.entries()].sort((a, b) => b[1] - a[1]);
  const maks = wiersze[0][1];
  const W = 400, wiersz = 22, et = 170;
  const svg = el('svg', { viewBox: `0 0 ${W} ${wiersze.length * wiersz + 4}`, width: '100%', role: 'img', 'aria-label': T('Akapity rozdziału według miejsca', 'Chapter paragraphs by place') });
  wiersze.forEach(([mi, n], i) => {
    const y = i * wiersz + 4;
    const nazwa = D.miejsca[mi].nazwa;
    svg.append(el('text', { x: et - 6, y: y + 12, 'text-anchor': 'end' }, nazwa.length > 27 ? nazwa.slice(0, 26) + '…' : nazwa));
    const w = Math.max(2, ((W - et - 40) * n) / maks);
    svg.append(el('rect', { x: et, y: y + 3, width: w, height: 12, rx: 3, fill: PALETA[motyw()][0] }));
    svg.append(el('text', { x: et + w + 4, y: y + 13 }, String(n)));
  });
  return h('div', {}, svg, h('p', { class: 'meta' }, T('Długość słupka: liczba akapitów rozdziału w danym miejscu.', 'Bar length: number of chapter paragraphs set in the place.')));
}

const TEKSTY = new Map();
async function budujTekst(t, id) {
  t.append(h('p', { class: 'meta' }, T('Wczytuję tekst…', 'Loading text…')));
  try {
    if (!TEKSTY.has(id)) {
      const odp = await fetch(`dane/${KSIAZKA}/${id}.json`);
      if (!odp.ok) throw new Error(odp.status);
      TEKSTY.set(id, await odp.json());
    }
  } catch (e) {
    t.replaceChildren(h('p', {}, T('Nie udało się wczytać tekstu rozdziału.', 'Could not load the chapter text.')));
    return;
  }
  if (!S.panel || S.panel.zakladka !== 'tekst') return;
  const r = ROZDZIAL.get(id);
  const akapity = TEKSTY.get(id).akapity;
  const box = h('div', { class: 'tekst-rozdzialu' });
  for (const sid of r.sceny) {
    const s = SCENA.get(sid);
    const nagl = h('div', { class: 'scena-nagl' }, h('strong', {}, `${T('Scena', 'Scene')} ${s.nr}: ${s.tytul}`), `${D.miejsca[s.miejsce].nazwa}. `,
      s.nr > 1 ? h('span', { class: 'meta' }, `${T('Model zaczął tu nową scenę, bo', 'The model started a new scene here because')}: ${s.powod}`) : null);
    box.append(nagl);
    for (let i = s.od; i <= s.do; i++) box.append(h('p', {}, h('span', { class: 'nr' }, i), akapity[i - 1]));
  }
  t.replaceChildren(h('div', { class: 'meta' }, `${r.tomNazwa}, ${T('rozdział', 'chapter')} ${r.rzym}: ${cud(r.tytul)} · ${T('tekst', 'Polish text')}: ${D.meta.zrodlo}`), box);
}

// ---------- tabela (widok bez koloru) ----------
function rysujTabele() {
  const box = $('tabela');
  box.replaceChildren();
  const tab = h('table');
  if (S.widok === 'rozdzialy') {
    tab.append(h('caption', {}, T(`Postacie na wykresie (${WIDOCZNE.length}) — dane z potoku LLM`, `Characters on the chart (${WIDOCZNE.length}): data from the LLM pipeline`)));
    tab.append(h('thead', {}, h('tr', {}, h('th', {}, T('Postać', 'Character')), h('th', {}, T('Grupa', 'Group')), h('th', { class: 'liczba' }, T('Scen', 'Scenes')),
      h('th', { class: 'liczba' }, T('Rozdziałów', 'Chapters')), h('th', {}, T('Pierwszy rozdział', 'First chapter')), h('th', {}, T('Opis', 'Description')))));
    const tb = h('tbody');
    for (const p of WIDOCZNE) {
      const P = D.postacie[p];
      const pierwszy = ROZDZIAL.get(D.sceny[P.pierwsza].r);
      tb.append(h('tr', {}, h('td', {}, P.nazwa), h('td', {}, P.grupa), h('td', { class: 'liczba' }, P.sceny), h('td', { class: 'liczba' }, P.rozdzialy),
        h('td', {}, `${pierwszy.tomNazwa}, ${pierwszy.rzym}`), h('td', {}, P.opis)));
    }
    tab.append(tb);
  } else {
    const r = ROZDZIAL.get(S.rozdzial);
    tab.append(h('caption', {}, `${T('Sceny rozdziału', 'Scenes of chapter')} ${r.rzym}: ${cud(r.tytul)}`));
    tab.append(h('thead', {}, h('tr', {}, h('th', { class: 'liczba' }, T('Nr', 'No.')), h('th', {}, T('Scena', 'Scene')), h('th', {}, T('Miejsce', 'Place')),
      h('th', { class: 'liczba' }, T('Nastrój', 'Mood')), h('th', { class: 'liczba' }, T('Konflikt', 'Conflict')), h('th', {}, T('Postacie (od najważniejszej)', 'Characters (most important first)')))));
    const tb = h('tbody');
    for (const sid of r.sceny) {
      const s = SCENA.get(sid);
      tb.append(h('tr', {}, h('td', { class: 'liczba' }, s.nr), h('td', {}, s.tytul), h('td', {}, D.miejsca[s.miejsce].nazwa),
        h('td', { class: 'liczba' }, znak(s.nastroj)), h('td', { class: 'liczba' }, fmt(s.konflikt)),
        h('td', {}, s.postacie.map((e) => D.postacie[e.p].nazwa).join(', '))));
    }
    tab.append(tb);
  }
  box.append(tab);
}

function opisDlaCzytnika() {
  const n = D.rozdzialy.length;
  $('opis-wykresu').textContent = S.widok === 'rozdzialy'
    ? T(`Wykres wstęg fabuły: ${WIDOCZNE.length} najczęstszych postaci w ${n} rozdziałach. Oś pozioma: rozdziały. ` +
      `Oś pionowa: ${$('os-y').selectedOptions[0].textContent}. Ten sam zestaw danych pokazuje przycisk Tabela.`,
      `Story ribbon chart: the ${WIDOCZNE.length} most frequent characters in ${n} chapters. Horizontal axis: chapters. ` +
      `Vertical axis: ${$('os-y').selectedOptions[0].textContent}. The Table button shows the same data.`)
    : T(`Wykres wstęg fabuły: sceny rozdziału ${ROZDZIAL.get(S.rozdzial).rzym}. Szczegóły w przycisku Tabela.`,
      `Story ribbon chart: scenes of chapter ${ROZDZIAL.get(S.rozdzial).rzym}. Details under the Table button.`);
}

// ---------- sterowanie ----------
function pokazSceny(id) {
  S.widok = 'sceny';
  S.rozdzial = id;
  $('widok').value = 'sceny';
  $('wybor-rozdzialu').value = id;
  $('wybor-rozdzialu-et').hidden = false;
  rysuj();
  $('przewijak').scrollLeft = 0;
}

function wypelnijSterowanie() {
  const osY = $('os-y');
  const opcje = [['miejsca', T('miejsca akcji', 'places')], ['postacie', T('postacie (tory)', 'characters (lanes)')], ['waznosc', T('ranking ważności', 'importance ranking')], ['nastroj', T('nastrój postaci', 'character mood')]];
  D.cechy.forEach((c, i) => opcje.push([`cecha:${i}`, `ranking: ${c.nazwa}`]));
  for (const [v, t] of opcje) osY.append(h('option', { value: v }, t));
  const kol = $('kolor');
  const ok = [['postac', T('postać (7 najczęstszych)', 'character (7 most frequent)')], ['grupa', T('grupa postaci', 'character group')], ['model', T('kolor od modelu', 'color chosen by the model')], ['waznosc', T('ważność w scenie', 'importance')], ['nastroj', T('nastrój postaci', 'character mood')]];
  D.kategorie.forEach((c, i) => ok.push([`kategoria:${i}`, `${T('kategoria', 'category')}: ${c.nazwa}`]));
  for (const [v, t] of ok) kol.append(h('option', { value: v }, t));
  const wr = $('wybor-rozdzialu');
  for (const r of D.rozdzialy) wr.append(h('option', { value: r.id }, `${r.tom === D.rozdzialy[0].tom ? 'I' : 'II'}.${r.rzym} ${r.tytul}`));
  const py = $('pytania');
  (D.pytania || []).forEach((q, i) => py.append(h('option', { value: i }, q.pytanie)));
  if (!(D.pytania || []).length) py.closest('label').hidden = true;

  $('widok').addEventListener('change', (e) => {
    if (e.target.value === 'sceny') pokazSceny(S.rozdzial || (S.panel && ROZDZIAL.has(S.panel.klucz) ? S.panel.klucz : D.rozdzialy[0].id));
    else { S.widok = 'rozdzialy'; $('wybor-rozdzialu-et').hidden = true; rysuj(); }
  });
  wr.addEventListener('change', (e) => pokazSceny(e.target.value));
  osY.addEventListener('change', (e) => { S.osY = e.target.value; rysuj(); });
  kol.addEventListener('change', (e) => { S.kolor = e.target.value; rysuj(); });
  $('ile').addEventListener('change', (e) => { S.ile = +e.target.value; rysuj(); });
  $('dlugosc').addEventListener('change', (e) => { S.dlugosc = e.target.checked; rysuj(); });
  $('tabela-przycisk').addEventListener('click', (e) => {
    S.tabela = !S.tabela;
    e.currentTarget.setAttribute('aria-pressed', S.tabela);
    $('tabela').hidden = !S.tabela;
    $('przewijak').hidden = S.tabela;
    if (S.tabela) rysujTabele(); else rysuj();
  });
  $('panel-zamknij').addEventListener('click', zamknijPanel);
  $('z-opis').addEventListener('click', () => pokazZakladke('opis'));
  $('z-tekst').addEventListener('click', () => pokazZakladke('tekst'));
  py.addEventListener('change', (e) => {
    if (e.target.value === '') return;
    const q = D.pytania[+e.target.value];
    pokazSceny(q.rozdzial);
    otworzScene(q.scena, q);
  });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && S.panel) zamknijPanel(); });
}

function obserwujMotyw() {
  const ustaw = (m) => { if (document.documentElement.dataset.theme !== m) { document.documentElement.dataset.theme = m; rysuj(); } };
  try {
    if (window.parent !== window) {
      const rodzic = window.parent.document.documentElement;
      new MutationObserver(() => ustaw(rodzic.classList.contains('dark') ? 'dark' : 'light')).observe(rodzic, { attributes: true, attributeFilter: ['class'] });
      return;
    }
  } catch (e) { /* inna domena: zostaje ustawienie systemu */ }
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (e) => ustaw(e.matches ? 'dark' : 'light'));
}

/** Wersja angielska: słowniki z dane/<książka>.en.json podmieniają nazwy w danych, napisy w HTML z data-en. */
async function przetlumacz() {
  document.documentElement.lang = 'en';
  document.querySelectorAll('[data-en]').forEach((e) => { e.textContent = e.dataset.en; });
  document.querySelectorAll('[data-en-aria]').forEach((e) => e.setAttribute('aria-label', e.dataset.enAria));
  let S2;
  try {
    const odp = await fetch(`dane/${KSIAZKA}.en.json`);
    if (!odp.ok) return;
    S2 = await odp.json();
  } catch (e) { return; }
  const m = (slownik, x) => (slownik && slownik[x]) || x;
  if (S2.tytul) { D.meta.tytul = S2.tytul; document.title = `Story ribbons: “${S2.tytul}”`; }
  Object.assign(D.meta, S2.meta || {});
  for (const r of D.rozdzialy) {
    r.pamietnik = /Pamiętnik/.test(r.tytul);
    r.tytul = m(S2.rozdzialy, r.id) === r.id ? r.tytul : S2.rozdzialy[r.id];
    r.tomNazwa = m(S2.tomy, r.tomNazwa);
  }
  for (const x of D.miejsca) x.nazwa = m(S2.miejsca, x.nazwa);
  for (const p of D.postacie) p.grupa = m(S2.grupy, p.grupa);
  D.grupy = D.grupy.map((g) => m(S2.grupy, g));
  EPIZOD = m(S2.grupy, EPIZOD);
  for (const t of D.motywy) t.nazwa = m(S2.motywy, t.nazwa);
  for (const s of D.sceny) if (s.granica) s.granica = m(S2.granice, s.granica);
  for (const c of D.cechy) { const e = S2.cechy && S2.cechy[c.nazwa]; if (e) { c.nazwa = e.nazwa; c.opis = e.opis; } }
  for (const k of D.kategorie) {
    const e = S2.kategorie && S2.kategorie[k.nazwa];
    if (!e) continue;
    k.nazwa = e.nazwa;
    k.wartosci = k.wartosci.map((v) => m(e.wartosci, v));
    for (const a of Object.values(k.przypisania)) a.w = m(e.wartosci, a.w);
  }
  for (const q of D.pytania || []) { const e = S2.pytania && S2.pytania[q.pytanie]; if (e) { q.pytanie = e.pytanie; q.odpowiedz = e.odpowiedz; } }
}

async function start() {
  try {
    const odp = await fetch(`dane/${KSIAZKA}.json`);
    if (!odp.ok) throw new Error(odp.status);
    D = await odp.json();
  } catch (e) {
    $('podtytul').textContent = T('Nie udało się wczytać danych wykresu.', 'Could not load the chart data.');
    return;
  }
  if (EN) await przetlumacz();
  przygotuj();
  $('tytul').textContent = `${T('Wstęgi fabuły', 'Story ribbons')}: ${cud(D.meta.tytul)}`;
  $('podtytul').textContent = `${D.meta.autor}, ${D.meta.rok} · ${T(`${D.rozdzialy.length} rozdziałów, ${D.sceny.length} scen, ${D.postacie.length} postaci`, `${D.rozdzialy.length} chapters, ${D.sceny.length} scenes, ${D.postacie.length} characters`)}`;
  const zr = $('zrodlo');
  zr.append(`${T('Dane', 'Data')}: ${D.meta.model}, ${T('potok wstegi-fabuly', 'wstegi-fabuly pipeline')}${D.meta.pochodzenie ? ' (' + D.meta.pochodzenie + ')' : ''}. ${T('Tekst', 'Text')}: `,
    h('a', { href: D.meta.zrodlo_url, target: '_blank', rel: 'noopener' }, D.meta.zrodlo),
    T('. Oceny, streszczenia i podział na sceny są interpretacją modelu, nie faktami o powieści.', '. Ratings, summaries and the scene split are the model’s interpretation, not facts about the novel. Scene titles, summaries, emotions and quotes are in Polish, like the novel.'));
  wypelnijSterowanie();
  obserwujMotyw();
  rysuj();
  let czas;
  new ResizeObserver(() => { clearTimeout(czas); czas = setTimeout(rysuj, 120); }).observe($('przewijak'));
}
start();
