# Phase 4 — Smart Library

## 04.01 Local audio library (implemented, CI pending)
Explicit copy to IndexedDB with title, author, collection, favorite and ordered File records. 500 MB limit per book, quota errors handled, no server. Originals must be retained; browser storage can be evicted. Search, collection text, favorites, delete, reopen in player, resume most recently played chapter using existing optional progress history. Filename/size/modified-date matching is not cryptographic. Library deletion does not remove separate playback history. No persistent file handles or account.

## 04.02–04.05 pending
Collection editing and dedicated filters, library history/statistics, bookmarks/annotations, secure PDF/EPUB reading (review format parsers and CSP before enabling). No promise of durable offline availability until app-shell caching is implemented.

## Acceptance
Synthetic WAV import, reload, favorite, search, reopen, deletion and responsive tests; no network upload; preserve all Phase 1–3 checks. Real browser storage quota/eviction and mobile device tests pending.
