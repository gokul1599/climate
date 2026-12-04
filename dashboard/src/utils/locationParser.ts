import { INDIAN_LOCATIONS, OfflineLocationRecord } from '../data/indianLocations';

export type LocationRole = 'user' | 'reference' | 'compare' | 'inspect';
export type QueryFocusMetric = 'all' | 'tp' | 't2m' | 'wind' | 'tcwv' | 'msl';

export type LocationQueryStatus =
  | 'ok'
  | 'needs_user_location'
  | 'ambiguous_user_location'
  | 'ambiguous_reference'
  | 'unknown_location'
  | 'empty';

export interface ParsedLocationMatch {
  key: string;
  record?: OfflineLocationRecord;
  label: string;
  state: string;
  lat: number;
  lon: number;
  role: LocationRole;
  matchedText: string;
  correctedFrom?: string;
  isCoordinateQuery?: boolean;
  charIndex: number;
}

export interface ParsedLocationQuery {
  rawQuery: string;
  status: LocationQueryStatus;
  action: 'compare' | 'inspect' | 'inspect_user' | 'clarify';
  locations: ParsedLocationMatch[];
  userLocationKey: string | null;
  focusMetric: QueryFocusMetric;
  asksLiveWeather: boolean;
  mentionsHistoricalContext: boolean;
  asksAboutUserLocation: boolean;
  unknownTokens: string[];
  clarificationMessage: string | null;
}

const STOPWORDS = new Set([
  'the', 'a', 'an', 'in', 'at', 'on', 'of', 'for', 'to', 'from', 'and', 'or', 'is', 'are', 'was',
  'were', 'what', 'which', 'where', 'show', 'me', 'compare', 'between', 'across', 'weather',
  'forecast', 'rainfall', 'rain', 'temp', 'temperature', 'wind', 'winds', 'conditions', 'moisture',
  'humidity', 'pressure', 'today', 'tomorrow', 'yesterday', 'currently', 'now', 'right', 'please',
  'tell', 'about', 'live', 'current', 'actual', 'simulated', 'model', 'city', 'cities', 'town',
  'district', 'state', 'location', 'place', 'area', 'near', 'higher', 'lower', 'warmer', 'hotter',
  'more', 'less', 'both', 'all', 'my', 'i', 'im', 'am', 'live', 'stay', 'staying', 'there', 'here',
  'india', 'will', 'be', 'it', 'raining', 'monsoon', 'day', 'days', 'next', 'this', 'week',
  'nenu', 'naa', 'na', 'lo', 'unnanu', 'vunnanu', 'evaru', 'ela', 'undi', 'varsham', 'ekkada',
]);

const AMBIGUOUS_LANDMARK_RE =
  /\b(?:my\s+(?:college|university|school|office|workplace|home|house|hostel|campus|village|hometown|town|area)|nearby\s+place|this\s+place)\b/i;

const UNKNOWN_PLACEHOLDER_RE =
  /\b(?:an?\s+)?(?:unknown\s+(?:village|city|town|place|location)|nowhere|somewhere)\b/i;

const USER_LOCATION_PATTERNS: RegExp[] = [
  /\bi\s*(?:am|'m)\s+(?:currently|now|presently|right\s+now)?\s*(?:staying|living|located|based|residing)?\s*(?:in|at|near|from)\s+([^.!?;,\n]+)/gi,
  /\bi\s+(?:currently|now)?\s*(?:live|stay|reside)\s+(?:in|at)\s+([^.!?;,\n]+)/gi,
  /\bmy\s+(?:current\s+)?location\s+is\s+(?:in\s+|at\s+)?([^.!?;,\n]+)/gi,
  /\bat\s+my\s+(?:place|home|house|city)\s+(?:in|at)\s+([^.!?;,\n]+)/gi,
  /\bnenu\s+([^\s.!?;,\n]+)\s*(?:lo|loo)\s*(?:unnanu|vunnanu)\b/gi,
  /నేను\s+([^\s.!?;,\n]+)\s*లో\s*ఉన్నాను/gi,
];

const USER_LOCATION_REQUEST_RE =
  /\b(?:my\s+location|my\s+city|my\s+area|my\s+forecast|my\s+weather|at\s+my\s+location|where\s+i\s+am|నా\s*లొకేషన్)\b/i;

const LIVE_WEATHER_RE =
  /\b(?:actual\s+weather|live\s+weather|real[- ]?time\s+weather|right\s+now|actual\s+current|current\s+weather\s+now|observ(?:ed|ation)\s+today)\b/i;

const HISTORICAL_CONTEXT_RE =
  /\b(?:yesterday|last\s+night|last\s+week|two\s+days\s+ago|earlier\s+today|was\s+raining|it\s+rained|did\s+it\s+rain|ninna|నిన్న)\b/i;

const COMPARE_CUE_RE = /\b(?:compare|comparison|versus|vs\.?|difference|between|which\s+(?:city|one|location)\s+has|warmer|wetter|windier|higher|పోల్చండి)\b/i;

interface AliasEntry {
  term: string;
  lowerTerm: string;
  isAscii: boolean;
  record: OfflineLocationRecord;
}

const ALIAS_ENTRIES: AliasEntry[] = (() => {
  const entries: AliasEntry[] = [];
  for (const rec of INDIAN_LOCATIONS) {
    const terms = [rec.canonicalName, ...rec.aliases];
    for (const term of terms) {
      entries.push({
        term,
        lowerTerm: term.toLowerCase(),
        isAscii: /^[\x00-\x7F]+$/.test(term),
        record: rec,
      });
    }
  }
  // Prefer longer matches first (e.g. "New Delhi" before "Delhi")
  entries.sort((a, b) => b.term.length - a.term.length);
  return entries;
})();

const TELUGU_SUFFIXES = ['లోపల', 'నుండి', 'నుంచి', 'లో', 'కి', 'కు', 'తో', 'ని', 'ను'];

function escapeRegex(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function damerauLevenshtein(a: string, b: string): number {
  const m = a.length;
  const n = b.length;
  const dp: number[][] = Array.from({ length: m + 1 }, () => Array(n + 1).fill(0));
  for (let i = 0; i <= m; i++) dp[i][0] = i;
  for (let j = 0; j <= n; j++) dp[0][j] = j;
  for (let i = 1; i <= m; i++) {
    for (let j = 1; j <= n; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      dp[i][j] = Math.min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost);
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
        dp[i][j] = Math.min(dp[i][j], dp[i - 2][j - 2] + 1);
      }
    }
  }
  return dp[m][n];
}

function detectFocusMetric(query: string): QueryFocusMetric {
  const q = query.toLowerCase();
  if (/\b(?:rain|rainfall|precip|precipitation|shower|monsoon\s+rain|వాన|వర్షం)\b/.test(q)) {
    return 'tp';
  }
  if (/\b(?:wind|winds|breeze|gust|speed|gaali|గాలి)\b/.test(q)) {
    return 'wind';
  }
  if (/\b(?:temp|temperature|hot|warm|cool|heat|వేడి|ఉష్ణోగ్రత)\b/.test(q)) {
    return 't2m';
  }
  if (/\b(?:moisture|humidity|vapour|vapor|tcwv|తేమ)\b/.test(q)) {
    return 'tcwv';
  }
  if (/\b(?:pressure|msl|hpa|barometric|పీడనం)\b/.test(q)) {
    return 'msl';
  }
  return 'all';
}

function extractCoordinateMatches(query: string): ParsedLocationMatch[] {
  const matches: ParsedLocationMatch[] = [];
  const seenSpans: [number, number][] = [];
  // Matches formats like "17.68, 83.22", "17.68°N, 83.22°E", "lat 17.68 lon 83.22"
  const coordRegex =
    /(?:lat(?:itude)?\s*[:=]?\s*)?(-?\d{1,2}(?:\.\d+)?)\s*°?\s*([NS])?(?:\s*[,;/]\s*|\s+(?:lon(?:gitude)?\s*[:=]?\s*)?)(-?\d{1,3}(?:\.\d+)?)\s*°?\s*([EW])?/gi;

  let m: RegExpExecArray | null;
  while ((m = coordRegex.exec(query)) !== null) {
    const rawLat = parseFloat(m[1]);
    const ns = (m[2] || '').toUpperCase();
    const rawLon = parseFloat(m[3]);
    const ew = (m[4] || '').toUpperCase();
    // Require either a decimal point, compass letter, or explicit comma/lat-lon cue so single numbers like "day 5" don't match
    const hasCoordSignal =
      m[0].includes(',') ||
      m[0].includes('.') ||
      Boolean(ns || ew) ||
      /lat|lon/i.test(m[0]);
    if (!hasCoordSignal || Number.isNaN(rawLat) || Number.isNaN(rawLon)) continue;

    const lat = ns === 'S' ? -Math.abs(rawLat) : rawLat;
    const lon = ew === 'W' ? -Math.abs(rawLon) : rawLon;
    if (Math.abs(lat) > 90 || Math.abs(lon) > 180) continue;

    const start = m.index;
    const end = start + m[0].length;
    seenSpans.push([start, end]);
    matches.push({
      key: `coord:${lat.toFixed(2)},${lon.toFixed(2)}`,
      label: `Coordinates (${lat.toFixed(2)}°, ${lon.toFixed(2)}°)`,
      state: 'Custom Coordinates',
      lat,
      lon,
      role: 'inspect',
      matchedText: m[0].trim(),
      isCoordinateQuery: true,
      charIndex: start,
    });
  }
  return matches;
}

function findDirectLocationSpans(
  query: string,
): { match: ParsedLocationMatch; start: number; end: number }[] {
  const results: { match: ParsedLocationMatch; start: number; end: number }[] = [];
  const occupied: [number, number][] = [];
  const overlaps = (s: number, e: number) => occupied.some(([a, b]) => s < b && e > a);

  const lower = query.toLowerCase();
  for (const entry of ALIAS_ENTRIES) {
    if (entry.isAscii) {
      const re = new RegExp(`(^|[^a-z0-9])(${escapeRegex(entry.lowerTerm)})(?=$|[^a-z0-9])`, 'g');
      let m: RegExpExecArray | null;
      while ((m = re.exec(lower)) !== null) {
        const start = m.index + m[1].length;
        const end = start + m[2].length;
        if (overlaps(start, end)) continue;
        // Guard short abbreviations like "bom" or "hyd" or "blr" inside lowercase prose unless uppercase or standalone cue
        if (entry.term.length <= 3) {
          const origSlice = query.slice(start, end);
          const before = query.slice(Math.max(0, start - 15), start).toLowerCase();
          const hasCue =
            origSlice === origSlice.toUpperCase() ||
            /\b(?:in|at|to|from|between|and|compare|,)\s+$/.test(before);
          if (!hasCue) continue;
        }
        occupied.push([start, end]);
        results.push({
          match: {
            key: entry.record.id,
            record: entry.record,
            label: entry.record.canonicalName,
            state: entry.record.state,
            lat: entry.record.lat,
            lon: entry.record.lon,
            role: 'inspect',
            matchedText: query.slice(start, end),
            charIndex: start,
          },
          start,
          end,
        });
      }
    } else {
      // Unicode Telugu term matching: allow Telugu case suffixes after the city token
      let searchFrom = 0;
      while (searchFrom < query.length) {
        const idx = query.indexOf(entry.term, searchFrom);
        if (idx === -1) break;
        const start = idx;
        let end = idx + entry.term.length;
        const prevChar = start > 0 ? query[start - 1] : ' ';
        const nextSlice = query.slice(end);
        const matchingSuffix = TELUGU_SUFFIXES.find((suf) => nextSlice.startsWith(suf));
        if (matchingSuffix) {
          end += matchingSuffix.length;
        }
        const boundaryBefore = /[\s,.;:!?'"()-]/.test(prevChar) || start === 0;
        const afterChar = end < query.length ? query[end] : ' ';
        const boundaryAfter = /[\s,.;:!?'"()-]/.test(afterChar) || end === query.length;
        if (boundaryBefore && boundaryAfter && !overlaps(start, end)) {
          occupied.push([start, end]);
          results.push({
            match: {
              key: entry.record.id,
              record: entry.record,
              label: entry.record.canonicalName,
              state: entry.record.state,
              lat: entry.record.lat,
              lon: entry.record.lon,
              role: 'inspect',
              matchedText: query.slice(start, end),
              charIndex: start,
            },
            start,
            end,
          });
        }
        searchFrom = end;
      }
    }
  }

  return results;
}

function findFuzzyAndUnknownCandidates(
  query: string,
  coveredSpans: [number, number][],
): { corrected: ParsedLocationMatch[]; unknownTokens: string[] } {
  const corrected: ParsedLocationMatch[] = [];
  const unknownTokens: string[] = [];
  const seenOffsets = new Set<number>();

  const tryMatchToken = (token: string, start: number, recordUnknown: boolean) => {
    const end = start + token.length;
    if (seenOffsets.has(start) || coveredSpans.some(([a, b]) => start < b && end > a)) return;
    seenOffsets.add(start);

    const lowerTok = token.toLowerCase();
    if (
      STOPWORDS.has(lowerTok) ||
      /^(?:the|an?|some|any|this|that|another|other|much|many|vs|versus)$/.test(lowerTok)
    ) {
      return;
    }

    let best: { rec: OfflineLocationRecord; dist: number; alias: string } | null = null;
    let tie = false;
    for (const entry of ALIAS_ENTRIES) {
      if (!entry.isAscii || entry.lowerTerm.length < 5) continue;
      if (Math.abs(entry.lowerTerm.length - lowerTok.length) > 2) continue;
      const dist = damerauLevenshtein(lowerTok, entry.lowerTerm);
      const maxAllowed = lowerTok.length >= 8 ? 2 : 1;
      if (dist > 0 && dist <= maxAllowed) {
        if (!best || dist < best.dist) {
          best = { rec: entry.record, dist, alias: entry.term };
          tie = false;
        } else if (dist === best.dist && entry.record.id !== best.rec.id) {
          tie = true;
        }
      }
    }

    if (best && !tie) {
      corrected.push({
        key: best.rec.id,
        record: best.rec,
        label: best.rec.canonicalName,
        state: best.rec.state,
        lat: best.rec.lat,
        lon: best.rec.lon,
        role: 'inspect',
        matchedText: token,
        correctedFrom: token,
        charIndex: start,
      });
    } else if (
      recordUnknown &&
      !/^(?:rain|raining|weather|forecast|rainfall|wind|temp|college|village|office|school|home|location|city|cities)$/i.test(
        token,
      )
    ) {
      unknownTokens.push(token);
    }
  };

  // Explicit location prepositions or list connectors ("Compare X and Y")
  const slotRe = /\b(?:in|at|from|to|near|compare|between|and|vs)\s+([a-zA-Z]{4,24})/g;
  let m: RegExpExecArray | null;
  while ((m = slotRe.exec(query)) !== null) {
    const token = m[1];
    const start = m.index + m[0].lastIndexOf(token);
    const isStrongPreposition = /\b(?:in|at|from|near|between|compare)\b/i.test(m[0].split(/\s+/)[0]);
    tryMatchToken(token, start, isStrongPreposition);
  }

  // Also allow standalone short fuzzy city queries like "Hyderbad" or "Vishakapatnam"
  const wordRe = /\b([a-zA-Z]{5,24})\b/g;
  while ((m = wordRe.exec(query)) !== null) {
    tryMatchToken(m[1], m.index, false);
  }

  return { corrected, unknownTokens };
}

export function parseLocationQuery(rawQuery: string): ParsedLocationQuery {
  const trimmed = rawQuery.trim();
  const focusMetric = detectFocusMetric(trimmed);
  const asksLiveWeather = LIVE_WEATHER_RE.test(trimmed);
  const mentionsHistoricalContext = HISTORICAL_CONTEXT_RE.test(trimmed);
  const asksAboutUserLocation = USER_LOCATION_REQUEST_RE.test(trimmed);

  if (!trimmed) {
    return {
      rawQuery,
      status: 'empty',
      action: 'clarify',
      locations: [],
      userLocationKey: null,
      focusMetric,
      asksLiveWeather,
      mentionsHistoricalContext,
      asksAboutUserLocation,
      unknownTokens: [],
      clarificationMessage:
        'Enter a city, district, coordinates, or comparison question (for example: "Compare rainfall in Vizag, Hyderabad and Bengaluru").',
    };
  }

  const coordMatches = extractCoordinateMatches(trimmed);
  const directSpans = findDirectLocationSpans(trimmed);
  const coveredSpans: [number, number][] = directSpans.map((d) => [d.start, d.end]);
  const { corrected, unknownTokens } = findFuzzyAndUnknownCandidates(trimmed, coveredSpans);

  // Deduplicate keeping earliest role context, merge direct + coord + spell-corrected
  const combinedRaw: ParsedLocationMatch[] = [
    ...coordMatches,
    ...directSpans.map((d) => d.match),
    ...corrected,
  ].sort((a, b) => a.charIndex - b.charIndex);

  const uniqueMap = new Map<string, ParsedLocationMatch>();
  for (const item of combinedRaw) {
    if (!uniqueMap.has(item.key)) {
      uniqueMap.set(item.key, { ...item });
    }
  }
  const locations = Array.from(uniqueMap.values());

  // Determine explicit user-location assertions
  const declaredUserKeys = new Set<string>();
  for (const pat of USER_LOCATION_PATTERNS) {
    pat.lastIndex = 0;
    let m: RegExpExecArray | null;
    while ((m = pat.exec(trimmed)) !== null) {
      const clauseText = m[0];
      const clauseStart = m.index;
      const clauseEnd = clauseStart + clauseText.length;
      for (const loc of locations) {
        if (loc.charIndex >= clauseStart && loc.charIndex < clauseEnd) {
          declaredUserKeys.add(loc.key);
        }
      }
      // Also match stripped Telugu token inside clauseText for short patterns like "nenu Xlo unnanu"
      if (declaredUserKeys.size === 0 && m[1]) {
        const inner = m[1].toLowerCase().trim();
        for (const loc of locations) {
          if (inner.includes(loc.matchedText.toLowerCase())) {
            declaredUserKeys.add(loc.key);
          }
        }
      }
    }
  }

  // Handle multiple explicit user-location claims (ambiguous)
  if (declaredUserKeys.size > 1) {
    const names = Array.from(declaredUserKeys)
      .map((k) => locations.find((l) => l.key === k)?.label ?? k)
      .join(' vs ');
    return {
      rawQuery,
      status: 'ambiguous_user_location',
      action: 'clarify',
      locations,
      userLocationKey: null,
      focusMetric,
      asksLiveWeather,
      mentionsHistoricalContext,
      asksAboutUserLocation,
      unknownTokens,
      clarificationMessage: `Multiple user locations were stated (${names}). Which city should I treat as your current location?`,
    };
  }

  const userLocationKey = declaredUserKeys.size === 1 ? Array.from(declaredUserKeys)[0] : null;
  const hasCompareCue = COMPARE_CUE_RE.test(trimmed);

  // Assign contextual roles cleanly (never assuming first city is user's location)
  for (const loc of locations) {
    if (loc.key === userLocationKey) {
      loc.role = 'user';
    } else if (
      mentionsHistoricalContext &&
      userLocationKey &&
      loc.charIndex < (locations.find((l) => l.key === userLocationKey)?.charIndex ?? Infinity)
    ) {
      loc.role = 'reference';
    } else if (mentionsHistoricalContext && !userLocationKey && asksAboutUserLocation) {
      loc.role = 'reference';
    } else if (hasCompareCue || locations.length >= 2) {
      loc.role = 'compare';
    } else {
      loc.role = 'inspect';
    }
  }

  // Example G: User asks for "my location" without stating where they are
  if (asksAboutUserLocation && !userLocationKey) {
    const refNote =
      locations.length > 0
        ? `Recognized ${locations.map((l) => l.label).join(', ')} as reference, without assuming your location. `
        : '';
    return {
      rawQuery,
      status: 'needs_user_location',
      action: 'clarify',
      locations,
      userLocationKey: null,
      focusMetric,
      asksLiveWeather,
      mentionsHistoricalContext,
      asksAboutUserLocation,
      unknownTokens,
      clarificationMessage: `${refNote}Which city or location should I use for your location?`,
    };
  }

  // Example E: Ambiguous landmark without any resolved city
  if (locations.length === 0 && AMBIGUOUS_LANDMARK_RE.test(trimmed)) {
    return {
      rawQuery,
      status: 'ambiguous_reference',
      action: 'clarify',
      locations: [],
      userLocationKey: null,
      focusMetric,
      asksLiveWeather,
      mentionsHistoricalContext,
      asksAboutUserLocation,
      unknownTokens,
      clarificationMessage:
        'I cannot determine a city from a generic reference like "my college" or "home" offline. Please enter the city, district, or latitude/longitude coordinates.',
    };
  }

  // Example F: Explicit unknown village / unrecognized city
  if (locations.length === 0 && (UNKNOWN_PLACEHOLDER_RE.test(trimmed) || unknownTokens.length > 0)) {
    const unkLabel =
      unknownTokens.length > 0 ? `"${unknownTokens.join('", "')}"` : 'that location';
    return {
      rawQuery,
      status: 'unknown_location',
      action: 'clarify',
      locations: [],
      userLocationKey: null,
      focusMetric,
      asksLiveWeather,
      mentionsHistoricalContext,
      asksAboutUserLocation,
      unknownTokens,
      clarificationMessage: `Could not map ${unkLabel} reliably in the offline Indian location database. Please provide a nearby major city, district name, or decimal coordinates (for example: 17.69, 83.22).`,
    };
  }

  if (locations.length === 0) {
    return {
      rawQuery,
      status: 'unknown_location',
      action: 'clarify',
      locations: [],
      userLocationKey: null,
      focusMetric,
      asksLiveWeather,
      mentionsHistoricalContext,
      asksAboutUserLocation,
      unknownTokens,
      clarificationMessage:
        'No supported Indian city or coordinates were detected in your message. Try asking about cities such as Visakhapatnam (Vizag), Bengaluru, Hyderabad, Chennai, Mumbai, or New Delhi.',
    };
  }

  const action =
    locations.length >= 2
      ? 'compare'
      : userLocationKey
        ? 'inspect_user'
        : 'inspect';

  return {
    rawQuery,
    status: 'ok',
    action,
    locations,
    userLocationKey,
    focusMetric,
    asksLiveWeather,
    mentionsHistoricalContext,
    asksAboutUserLocation,
    unknownTokens,
    clarificationMessage: null,
  };
}
