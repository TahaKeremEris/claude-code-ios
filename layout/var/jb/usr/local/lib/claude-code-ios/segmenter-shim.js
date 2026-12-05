'use strict';
// segmenter-shim.js  (Claude Code Installer, unofficial)
//
// Preloaded with `node -r` by /var/jb/usr/local/bin/claude.
//
// The Node.js binary that ships with this package is a "small-icu" build.
// Claude Code measures terminal text width with Intl.Segmenter, and the
// native segmenter is not reliable on this build. This file replaces
// Intl.Segmenter with a small pure-JavaScript implementation.
//
// It is an approximation of UAX #29 (not a full implementation) and is meant
// for terminal width / cursor handling only.
//
// Set CLAUDE_IOS_NATIVE_SEGMENTER=1 to keep the built-in Intl.Segmenter.

if (process.env.CLAUDE_IOS_NATIVE_SEGMENTER === '1') {
  return;
}

function re(source, flags, fallback) {
  try {
    return new RegExp(source, flags);
  } catch (_) {
    return fallback;
  }
}

// Property escapes need ICU; keep simple fallbacks in case they are missing.
const RE_EXTEND = re(
  '^[\\p{M}\\p{Emoji_Modifier}\\u200C\\u200D\\uFE00-\\uFE0F\\u{E0020}-\\u{E007F}]$',
  'u',
  /^[̀-ͯ‌‍︀-️]$/
);
const RE_PICTO = re('^\\p{Extended_Pictographic}$', 'u', /^[©®‼-㊙]$/);
const RE_REGIONAL = re('^\\p{Regional_Indicator}$', 'u', /^[\u{1F1E6}-\u{1F1FF}]$/u);
const RE_WORD_CHAR = re('^[\\p{L}\\p{N}\\p{M}_]$', 'u', /^[A-Za-z0-9_À-￿]$/);
const RE_IDEOGRAPH = re(
  '^[\\p{Script=Han}\\p{Script=Hiragana}\\p{Script=Katakana}\\p{Script=Thai}]$',
  'u',
  /^[぀-ヿ㐀-鿿]$/
);
const RE_SPACE = /^\s$/;
const ZWJ = 0x200d;

// Splits a string into [index, text] pairs of Unicode code points.
function codePoints(str) {
  const out = [];
  let i = 0;
  for (const ch of str) {
    out.push([i, ch]);
    i += ch.length;
  }
  return out;
}

function graphemes(str) {
  const segs = [];
  let start = 0;
  let cur = '';
  let riCount = 0;
  let lastCp = 0;
  for (const [idx, ch] of codePoints(str)) {
    const cp = ch.codePointAt(0);
    let join = false;
    if (cur !== '') {
      if (lastCp === 0x0d && cp === 0x0a) join = true;
      else if (lastCp === 0x0d || lastCp === 0x0a) join = false;
      else if (cp === ZWJ || RE_EXTEND.test(ch)) join = true;
      else if (lastCp === ZWJ && RE_PICTO.test(ch)) join = true;
      else if (RE_REGIONAL.test(ch) && riCount % 2 === 1) join = true;
    }
    if (join) {
      cur += ch;
    } else {
      if (cur !== '') segs.push({ segment: cur, index: start });
      start = idx;
      cur = ch;
      riCount = 0;
    }
    riCount = RE_REGIONAL.test(ch) ? riCount + 1 : 0;
    lastCp = cp;
  }
  if (cur !== '') segs.push({ segment: cur, index: start });
  return segs;
}

function words(str) {
  const segs = [];
  const cps = codePoints(str);
  let i = 0;
  while (i < cps.length) {
    const [idx, ch] = cps[i];
    let text = ch;
    let wordLike = false;
    let j = i + 1;
    if (RE_SPACE.test(ch)) {
      while (j < cps.length && RE_SPACE.test(cps[j][1]) && cps[j][1] !== '\n' && ch !== '\n') {
        text += cps[j][1];
        j++;
      }
    } else if (RE_IDEOGRAPH.test(ch)) {
      wordLike = true;
    } else if (RE_WORD_CHAR.test(ch)) {
      wordLike = true;
      // letters/digits, plus an apostrophe or dot between two word characters
      while (j < cps.length) {
        const c = cps[j][1];
        const next = cps[j + 1] && cps[j + 1][1];
        if (RE_WORD_CHAR.test(c) && !RE_IDEOGRAPH.test(c)) {
          text += c;
          j++;
        } else if ((c === "'" || c === '’' || c === '.') && next && RE_WORD_CHAR.test(next) && !RE_IDEOGRAPH.test(next)) {
          text += c + next;
          j += 2;
        } else {
          break;
        }
      }
    }
    segs.push({ segment: text, index: idx, isWordLike: wordLike });
    i = j;
  }
  return segs;
}

function sentences(str) {
  const segs = [];
  const n = str.length;
  let start = 0;
  let i = 0;
  const isTerm = (c) => '.!?…。！？'.includes(c);
  const isClose = (c) => '"\'”’)]}'.includes(c);
  while (i < n) {
    const c = str[i];
    if (c === '\n') {
      segs.push({ segment: str.slice(start, i + 1), index: start });
      start = i + 1;
      i = start;
      continue;
    }
    if (isTerm(c)) {
      let j = i + 1;
      while (j < n && isTerm(str[j])) j++;
      while (j < n && isClose(str[j])) j++;
      const k = j;
      while (j < n && /[ \t]/.test(str[j])) j++;
      // a sentence ends at end of text, after a line break, or when whitespace is followed by more text
      if (j >= n || j > k || /[。！？]/.test(c)) {
        segs.push({ segment: str.slice(start, j), index: start });
        start = j;
      }
      i = Math.max(j, i + 1);
      continue;
    }
    i++;
  }
  if (start < n) segs.push({ segment: str.slice(start), index: start });
  return segs;
}

const GRANULARITIES = ['grapheme', 'word', 'sentence'];

class Segmenter {
  #locale;
  #granularity;

  constructor(locales, options) {
    let granularity = 'grapheme';
    if (options !== undefined && options !== null) {
      if (typeof options !== 'object' && typeof options !== 'function') {
        throw new TypeError('Intl.Segmenter options must be an object');
      }
      if (options.granularity !== undefined) {
        granularity = String(options.granularity);
        if (!GRANULARITIES.includes(granularity)) {
          throw new RangeError('Value ' + granularity + ' out of range for Intl.Segmenter options property granularity');
        }
      }
    }
    const first = Array.isArray(locales) ? locales[0] : locales;
    this.#locale = typeof first === 'string' && first !== '' ? first : 'en-US';
    this.#granularity = granularity;
  }

  segment(input) {
    const str = String(input);
    const granularity = this.#granularity;
    let cache = null;
    const list = () => {
      if (cache === null) {
        const raw = granularity === 'word' ? words(str) : granularity === 'sentence' ? sentences(str) : graphemes(str);
        cache = raw.map((s) => Object.assign({ segment: s.segment, index: s.index, input: str }, 'isWordLike' in s ? { isWordLike: s.isWordLike } : {}));
      }
      return cache;
    };
    return {
      containing(index) {
        let n = Number(index);
        n = Number.isNaN(n) ? 0 : Math.trunc(n);
        if (n < 0 || n >= str.length) return undefined;
        const segs = list();
        let lo = 0;
        let hi = segs.length - 1;
        while (lo <= hi) {
          const mid = (lo + hi) >> 1;
          const s = segs[mid];
          if (n < s.index) hi = mid - 1;
          else if (n >= s.index + s.segment.length) lo = mid + 1;
          else return s;
        }
        return undefined;
      },
      [Symbol.iterator]() {
        return list()[Symbol.iterator]();
      },
    };
  }

  resolvedOptions() {
    return { locale: this.#locale, granularity: this.#granularity };
  }

  static supportedLocalesOf(locales) {
    if (locales === undefined) return [];
    return (Array.isArray(locales) ? locales : [locales]).map(String);
  }
}

Object.defineProperty(Segmenter.prototype, Symbol.toStringTag, {
  value: 'Intl.Segmenter',
  configurable: true,
});

Object.defineProperty(Intl, 'Segmenter', {
  value: Segmenter,
  writable: true,
  configurable: true,
  enumerable: false,
});
