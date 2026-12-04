# MonsoonVerse — Location Recognition & NLP Test Report

**Test Suite:** `dashboard/src/__tests__/locationExplorer.test.tsx` (`npm test` -> **4 files, 22 tests passed in 12.04s**)

---

## 1. Verified Query Patterns & Intent Separation

| Scenario / Example | Input Prompt | Observed Parser Output | Result |
|---|---|---|---|
| **Example A (Two locations, explicit user role)** | `"It was raining in Vizag yesterday. I am currently in Bengaluru. What is the weather at my location?"` | `Visakhapatnam` (`role: 'reference'`), `Bengaluru` (`role: 'user'`), `action: 'compare'`, `mentionsHistoricalContext: true` | **PASS** |
| **Example B (Single city inspection)** | `"What is the weather in Hyderabad?"` | `Hyderabad` (`role: 'inspect'`), `action: 'inspect'` | **PASS** |
| **Example C (Explicit user forecast)** | `"I live in Warangal. Show me the forecast."` | `Warangal` (`role: 'user'`), `action: 'inspect_user'` | **PASS** |
| **Example D (3-city comparison)** | `"Compare rainfall in Vizag, Hyderabad and Bengaluru."` | `Visakhapatnam`, `Hyderabad`, `Bengaluru` (`role: 'compare'`, `focusMetric: 'tp'`) | **PASS** |
| **Example E (Ambiguous landmark)** | `"What is the weather near my college?"` | `status: 'ambiguous_reference'`, asks for city, district, or coordinates without guessing | **PASS** |
| **Example F (Unknown village)** | `"Show me the weather in an unknown village."` | `status: 'unknown_location'`, requests nearby city, district, or coordinates | **PASS** |
| **Example G (Reference without user city)** | `"It was raining in Vizag. What is the weather at my location?"` | `status: 'needs_user_location'`, retains `Visakhapatnam` as reference, asks `"Which city or location should I use for your location?"` | **PASS** |
| **Misspellings** | `"Compare Banglore and Hyderbad!"` | Recover `Bengaluru` & `Hyderabad`, transparently records `correctedFrom` | **PASS** |
| **Telugu Script + Mixed Input** | `"నేను బెంగళూరులో ఉన్నాను. విశాఖపట్నం వాన పోల్చండి."` | Strips Telugu suffix (`-లో`), assigns `userLocationKey = 'bengaluru'`, extracts `Visakhapatnam`, sets `focusMetric: 'tp'` | **PASS** |
| **Decimal Coordinates** | `"Inspect 17.68, 83.22"` | Parses coordinates cleanly without external geocoding | **PASS** |
| **Conflicting User Locations** | `"I am in Vizag and I live in Bengaluru"` | `status: 'ambiguous_user_location'`, asks user to pick active city | **PASS** |
| **Live Weather Request** | `"What is the actual live weather right now in Chennai?"` | `asksLiveWeather: true` -> triggers explicit simulated-forecast disclosure | **PASS** |
