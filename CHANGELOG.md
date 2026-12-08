# Comic Shelf: change log

## cr-v100 — 2026-12-07

- **Resume on series pages.** Every series page has a Resume button in its header, just left of Edit Order, the same size and style (40px+ tall). It opens the issue and page where you left off in that series, in page-turn modes and in Width. If the most recently read issue in the series is still in progress, Resume opens that issue at its saved page (labelled e.g. “Resume #2”). If that issue was finished, Resume opens the next unfinished issue in series order — following a custom Edit Order from v97 — at its start (e.g. “Resume #5”, or “Resume Annual #1”). If nothing in the series has been read yet, the button says “Start #1” and opens the first issue in order. If the series is fully read and there is no next issue, the button is hidden. Reading-list pages get the same button, following the list’s own order. The series carousel is not remounted when only the Resume label changes.
- Note: v98 and v99 were already released on Dec 5, so this release is cr-v100. The service-worker registration query in `src/body.html` had stayed at `sw.js?v=97`; it is now `sw.js?v=100`.
- New suite `test/e2e_v100.py`.

## cr-v99 — 2026-12-05

- **The Full Page pill no longer sits on the art in panel view.** The pill is the panel-view exit control (with the panel counter), and it used to stay pinned at the bottom of the screen for the whole read. It is reader chrome now: it hides with the top and bottom bars while you read and comes back, above the bottom bar, when a centre tap summons the interface. Double-tap still leaves panel view without it, and nothing changes outside panel view.

## cr-v98 — 2026-12-05

- **Cancelled page turns no longer go black.** A page turn builds its under/front/back faces from the same shared page canvases the live view is displaying; filling a face used to *move* a canvas out of the live view (or out of a sibling face), so a cancelled turn restored an empty page (black screen) and single-page peels rastered blank textures. Filling a page now copies a bitmap that is already on display elsewhere and only adopts one that is not — the same guard the inks path already used. Cancelled turns in both directions restore the current page at any release point, and the peel's back face shows the mirrored, paper-dimmed page from the first frame.
- **Tap the opening grid to skip it.** Tapping anywhere while the launch grid is up now starts the grid fly-out immediately. The skip listens on the document in the capture phase for pointer, touch and click (the old single pointerdown listener on the splash element did not reliably receive taps on iPad); the listeners remove themselves once the splash finishes.

## cr-v97 — 2026-12-03

- **Edit Order.** A series page has a visible Edit Order button (no long-press). The edit screen lists every issue with a 40×44 drag handle and 40×40 up/down arrows so annuals and specials can be put in the right place. Done saves a per-series custom order; Reset to automatic (inside that screen) clears it. That order drives the series page grid and carousel, Home series rows, Continue Reading’s next-issue, next/previous issue, and the Width end-of-issue Continue card. New issues not in a saved order append in automatic (file-name) order. Renaming or merging a series carries a saved order along.
- **Reading lists as books.** Each reading list has its own spine on the Home volume shelf, after the series spines and after the pinned tools spine, in the same shape, shading, and bands as a series book, with art from the list’s first cover. Tapping it opens the list. Deleting the list removes the spine. Arrange/hide still applies to Home category rows when that toggle is on; the shelf itself is unchanged otherwise.
- New suite `test/e2e_v97.py`.

## cr-v96 — 2026-12-02

- **Width mode: swipe from the left edge to go Home.** A left-edge swipe (starting within about 24px of the left side, then a mostly horizontal drag to the right past a threshold, or a quick flick) exits the reader back to the Home screen — the same place the **Shelf** button takes you, with an interactive iOS-style slide that follows your finger. Releasing early cancels and the page snaps back. Vertical scrolling, a horizontal drag that starts mid-screen, pinch zoom, and iPad system gestures are left alone. Your place in the issue is saved on the way out.
- New suite `test/e2e_v96.py`.


## cr-v95 — 2026-12-02

- **Width mode skips a blank first page.** If an issue starts with a mostly black or mostly white page (the same check page-turn has used since v19 — including a black sheet whose only art is a small “TM & ©” copyright label), vertical scroll no longer shows it. The issue opens on the first real page (the cover). The same skip applies when you continue into the next issue from the end-of-issue **Continue to #N** card. Interior blank pages were already skipped; a saved position inside the issue and the page counter stay consistent with the visible pages. Page-turn mode is unchanged (it still does not skip page 0).
- New suite `test/e2e_v95.py`.


## cr-v94 — 2026-12-02

- **The RTL reading-direction toggle is gone.** The reader top bar no longer has the ⇄ RTL button — only **1 page** and **Width** remain, laid out next to each other with no leftover gap. The Right-to-left (manga) checkbox is also gone from the Edit comic sheet, and there is no RTL option in Settings. Reading is always left-to-right. If a comic or series previously had RTL saved, that flag is ignored so nobody gets stuck with reversed pages.
- **Width (vertical scroll) no longer chains earlier issues above the one you opened,** and it no longer appends the next issue on its own. That auto-prepend was also the root of a jump: restoring scroll after a previous issue was inserted at the top could land you several issues earlier in the series. The reader starts only on the issue you selected (saved position inside that issue still works). At the end of an issue a choice card shows the next issue’s cover and a **Continue to #N** button, plus **Back to Library**. After you choose Continue, you can keep scrolling into that next issue.
- New suite `test/e2e_v94.py`.


## cr-v93 — 2026-12-02

- **Home’s tools live inside a book on the shelf.** The gear, Library, Timeline, Recently Added, and Shuffle icons sit inside a pinned first spine at the left of the volume shelf — same height, rounded edges, cylindrical shading, and thin silver bands near the top and bottom as the series books next to it, wide enough for the icons and close to a normal spine. The icons are white and evenly spaced between the bands. The tool spine stays put while the series spines scroll beside it; it is not tappable as a series (only the icons are, at least 36px). On a short shelf the icons and spacing shrink so all five fit between the bands without clipping.
- **Shuffle no longer uses a white circle.** The icon is plain: iOS green (#34C759) when shuffle is on and white when it is off, on Home and anywhere else the control appears. There is no active-tab highlight on Home (there is no Home icon there). The carousel size, the v83 fly-off, foil shine, the v81/v87 flicker fixes, and Add Comics in Settings are unchanged.
- New suite `test/e2e_v93.py`.

## cr-v92 — 2026-12-01

- **Home’s shelf column no longer has a Home button, and adding comics lives in Settings.** The Home column is now gear, Library, Timeline, Recently Added, and Shuffle, still stacked on the left with a little space between the tab group and Shuffle. The Home icon stays on Library, Timeline, Recently Added, and series pages so you can get back. The + import button is gone from the shelf and from those other screens’ top rows (Library’s Select is unchanged). Settings has a clear **Add Comics** button at the top that opens the same import menu as the old + (From Google Drive, Import Entire Drive Folder, From Files). If the library is empty, the empty state also has an Add Comics button that opens that same menu. The active-tab highlight, carousel size, v83 fly-off, foil shine, and the v81/v87 flicker fixes are unchanged.
- New suite `test/e2e_v92.py`.

## cr-v91 — 2026-12-01

- **Home shelf icons are a single column on the left.** Gear, the four tab icons (Home, Library, Timeline, Recently Added), shuffle, and + now stack vertically at the left end of the volume shelf, with a small gap between those groups. Nothing sits on the right, so the spines start beside the column and use the full remaining width (they still don’t slide under the buttons). On a short shelf the column can rise a little above the plank so every button stays at least 36px and tappable; the carousel size is unchanged. The compact horizontal icon row on Library, Timeline, Recently Added, and series pages is unchanged. The active-tab highlight, the v83 fly-off, foil shine, and the v81/v87 flicker fixes are unchanged.
- New suite `test/e2e_v91.py`.

## cr-v90 — 2026-12-01

- **Icons on the shelf.** The segmented Home / Library / Timeline / Recently Added control is gone from the header. Those four destinations are 40×40 icon-only buttons (house, books, clock, sparkle), the same size and style as shuffle and +, with the active tab highlighted in white. On Home they sit on the volume shelf with the gear on the left and shuffle and + on the right, as bookends around the spines — not a full-width bar — so the carousel can move up and grow into the freed space. Library, Timeline, Recently Added, and series pages keep the same compact icon set at the top so you can switch back, without bringing the old segmented bar back. The top safe area is respected (the Home carousel starts below it). Shuffle, foil shine, the v83 fly-off, the v81/v87 flicker fixes, the matched-color reader strip, and scroll-position memory are unchanged.
- New suite `test/e2e_v90.py`.

## cr-v89 — 2026-12-01

- **Writers and Artists are gone from series pages.** The pill-chip rows under the header art on a series or book page (Writers, Artists, and Covers) are removed, not hidden, and the space is closed up so the cover grid sits neatly under the header. Stored creator credits are unchanged and still show in Issue Info, About this issue, the Creators list, individual creator pages, and the Timeline artist filter. Home’s layout is unchanged.
- New suite `test/e2e_v89.py`.

## cr-v88 — 2026-12-01

- **Foil shine on the opening grid.** On each launch, three or four covers in the intro grid get a brief holographic foil shimmer — a diagonal iridescent streak that sweeps across the cover once (about 600–900 ms, slightly staggered). It finishes before or as the outward fly-off starts. The effect is a CSS overlay only (no canvas, no layout change). It is skipped when Reduce Motion is on. The v81 flicker fix, the v87 no-reload-mid-intro fix, and the v83 fly-off timing are unchanged, and Home’s layout is unchanged.
- New suite `test/e2e_v88.py`.

## cr-v87 — 2026-12-01

- **Page sharpness is gone.** The Off / Sharpen / AI upscale modes, the ••• menu control, Settings → Page sharpness, the progress ring, the “Already sharp” label, the upscale worker, and the vendored onnxruntime-web + Real-ESRGAN model are removed, not hidden. The `upscale-assets-v1` cache is deleted when the new service worker activates, and a leftover `cr.upscale` setting is cleared and ignored. Inks (the slider, worker bake-ahead, and preview) is unchanged.
- **The Home shuffle toggle sits next to +.** The icon-only shuffle button is in the top bar, immediately left of Import, the same size and style as +. It is no longer over the Home carousel. Home’s layout is otherwise unchanged.
- **The opening grid no longer reloads mid-animation.** The flicker after a second or two was the service worker calling `skipWaiting` as soon as it installed, taking over the page, and the page reloading on `controllerchange` while the intro was still playing — especially when opening the app after an update. A waiting worker now takes over after the grid, or on the next launch, and the page never reloads in the middle of the intro. The v81 flicker fix and the v83 outward fly-off are unchanged.
- **Width-scroll pages stay sharp when you scroll back (and forward).** v86 kept memory under budget by shrinking the keep window and dropping the page behind a fast flick to a low-res thumb, and that thumb could stay on screen after the scroll stopped. Full-res plains now stay for the visible pages and two on each side (at least two behind). Inks copies are evicted before plains, farthest first. A thumb is only a brief fallback; once you stop, any visible page still showing one is redrawn at full resolution right away. Canvas memory stays under the 200 MB iPad budget.
- New suite `test/e2e_v87.py`. Suites that only covered Page sharpness (v78, v79, v80, v82) are retired; the Sharpen/AI cases in v84 are dropped.

## cr-v86 — 2026-12-01

- **Width-scroll memory stays under the 200 MB iPad budget, even with Sharpen or AI plus Inks.** v85 could go to 209 MB (Sharpen+Inks) and 250–269 MB (AI+Inks) in the v84 suite, which is enough for iPad to blank canvases again. CSS Inks previews, worker bake results, low-res thumbs and next-issue preloads now all count in the same budget. When memory is tight, the farthest pages that aren’t on screen are evicted first, lookahead stays a cheap plain (or CSS Inks) bitmap, Inks/Sharpen/AI stay on the page you’re looking at, and leftover bitmaps are released. A finished AI page is no longer rebaked into a second full-size Inks copy.

## cr-v85 — 2026-12-01

- **No more black gaps while scrolling in Width, especially with Inks on.** In Fit width (continuous vertical scroll), the next page could sit as a black rectangle until Inks finished stripping the colour — because the reader waited for a full-quality bake on the main thread before showing anything, and only started that work when the page came on screen. Colour pages (Inks off) were already fine. Now the plain page goes on screen immediately, with a cheap grayscale Inks preview if Inks is on; the full bake runs ahead of the scroll in a worker and swaps in without a flash. Pages start loading as soon as you start scrolling, a few ahead in the direction you’re going (more on a fast flick), and if one still isn’t ready you see a low-res thumbnail of that page, not black. Memory stays within the v84 iPad budget: cheap plain pages ahead, Sharpen and Inks only on the page you’re looking at. White pages are still gone.
- **Home carousel: Chronological or Shuffled.** A small shuffle button at the top of Home (it highlights when it’s on) switches the cover carousel between release order and a shuffled order. The shuffle stays put until you tap the button again — it doesn’t reshuffle every time Home redraws — never puts the same issue next to itself, and still loops. Your choice is remembered on the device (`cr.carouselOrder`). Works on iPad, iPhone, and split view. Home’s layout is otherwise unchanged.
- **In Width mode, keep scrolling into the next issue.** When you reach the end of an issue, you can keep scrolling straight into the next one, using the same series / reading-list order as page-turn mode. A slim divider shows the next issue’s title. As you cross it, the current issue updates and progress is saved per issue (the one you finished is marked done, so Continue Reading is right). The next issue’s first pages are preloaded like any other page, within the same memory budget. If there’s no next issue, you still get The End / Back to Library.
- **The strip under the status bar matches the page.** In the reader, the black band under the iPadOS clock and battery takes on the colour of the top of the page you’re looking at (including as you scroll in Width). It eases from one colour to the next, uses the Inks look when Inks is on, and slightly darkens a very light page so the white clock stays readable (iOS can’t change the clock colour after launch). Home and Library are unchanged.
- New suite `test/e2e_v85.py`.

## cr-v84 — 2026-12-01

- **Pages no longer turn white while you scroll.** In vertical scroll (Fit width), pages could go to plain white rectangles a few seconds into a scroll and stay that way, with the sharpness ring spinning in the corner. Cause: scroll mode puts the cached page bitmap straight on screen, but the bitmap cache only counted the plain page (not the Sharpen, Inks and AI layers) and, in scroll mode, protected none of the pages on screen. As new pages rendered it evicted older ones and zeroed their canvases (to free iPad memory) while they were still showing, so the canvas's white background showed through; the page was never redrawn because it still "had" a canvas. Meanwhile the uncounted layers pushed total canvas memory past what WebKit allows (about 400 MB in a test run before the fix), which blanks or kills canvases on its own.
- Now: a canvas is only released once nothing shows it or holds it. Every page bitmap (plain page, Sharpen, Inks, AI, Inks anchors, on-screen copies, AI results) counts toward one budget (about 170 MB on iPad); the pages on screen are always kept; pages more than two away from the screen give up their bitmaps and are re-rendered when you come back. A new or upgraded version only replaces what's on screen once it's fully drawn. If WebKit refuses a new canvas, the reader frees memory and retries instead of showing an empty one.
- AI upscale follows the screen: queued work for pages you've scrolled past is dropped, a run in progress for one is cancelled (no half result kept), pages on screen go first, and the progress ring only tracks pages on screen. AI tiles now show up live on the page as they finish.
- New suite `test/e2e_v84.py` (44-page comic `testpdfs/Long_Scroll_01.pdf` from `test/gen_long_scroll.py`).

## cr-v83 — 2026-11-30

- **The opening grid flies off like it used to.** The v81 “covers land on the shelf” exit is gone: every cover flies outward again, the same way it did in v80 and earlier (about 700ms, easing out, with a little stagger and spin). The v81 flicker fix is kept — the grid stays on a black backdrop until every cover is decoded, then appears in one frame and does not change image until the fly-out; `will-change` is not cleared mid-flight; Home is measured off-screen and only revealed once the fly-out has started, so it cannot flash through. The v75 smoothness and no-adjacent-duplicate placement are unchanged. Home’s layout is unchanged. New suite `test/e2e_v83.py`; v81 landing assertions were updated for the revert.



## cr-v82 — 2026-11-30

- **Faster AI upscale.** The upscaler no longer always runs a full 2× on the whole page (on a 13-inch iPad that could be a hundred tiles and a minute of work). It now only runs when the source is softer than the pixels on screen — pages that are already sharp show a brief “Already sharp” and skip. When it does run, it feeds a downscaled input so the 4× model’s output matches the screen, streams tiles in reading order (visible area first, including in Width), and blends each tile in as it finishes so you see an improvement within a second or two. Neighbors are prefetched only after the page you’re looking at is done. A small percent ring appears near the top bar while a page is processing and hides itself when it’s done. WebGPU is still used when the v80 probe says it’s safe, with wasm SIMD and a single reused session as the fallback. Failures still show a specific “tap to retry” reason, never latch, and Sharpen stays on screen meanwhile. Turns stay smooth. New suite `test/e2e_v82.py`.


## cr-v81 — 2026-11-30

- **Covers land on the shelf.** When the opening grid flies out, in-progress Continue Reading covers now glide from their grid cell into their exact Continue Reading slot (about half a second, slightly staggered). Other covers fly outward as before. Those in-progress issues are always included in the opening grid — they used to be left out when the saved snapshot was already full — and identical neighbors are still avoided. Off-screen slots in the row fade in. If nothing is in progress, or if Reduce Motion is on, the intro behaves as it did. Home’s layout is unchanged.
- **The opening grid no longer flickers.** The gray placeholder tiles were painting first, then swapping to decoded covers; at the fly-out the backdrop also went transparent while Home was un-hidden, so Home could flash through, and toggling `will-change` mid-flight could dump a compositor layer. The grid now stays on a black backdrop until every cover is decoded, then appears in one frame and does not change image or visibility until the fly-out. Home is measured off-screen and only revealed once the Continue Reading covers are hidden, so the landing swap has no pop. New suite `test/e2e_v81.py`.


## cr-v80 — 2026-11-30

- **AI upscale works on iPad.** On a recent iPad (including the 13-inch iPad Air in the Home Screen app) choosing AI upscale no longer shows “isn’t available on this device” and then sticks on Sharpen. The earlier build treated a large retina page, a slow first run, or a stuck WebGPU check as “this device can’t run it.” The app now does a real start-up probe (load the model, run one tiny tile), always falls back to single-thread wasm when WebGPU is missing or hangs — Safari often has `navigator.gpu` in standalone and then fails — and never latches “unavailable.” A failed download or start shows a short reason under the control, for example “Download failed, tap to retry.” Tapping AI again, or reopening the app, always retries. Home is unchanged.
- New suite `test/e2e_v80.py`.


## cr-v79 — 2026-11-30

- **The page sharpness control now slides like an iOS segmented control.** In the reader ••• menu and in Settings → Page sharpness, a highlighted pill follows your finger as you drag across Off / Sharpen / AI (transform only, on animation frames), then snaps to the nearest option with a short spring. Tapping an option slides the pill there too. The hit area is 44 px tall, with `touch-action: none`, so the menu, a page swipe, or Settings scroll can't steal the gesture or close the menu mid-drag. The mode is not applied while you're dragging — it commits on release, and any heavy work (loading the AI model, re-baking pages) waits until the snap has finished, so the slide doesn't hitch. Same control in both places. Home is unchanged.
- New suite `test/e2e_v79.py`.


## cr-v78 — 2026-11-30

- **Page sharpness: Off, Sharpen, and AI upscale.** In the reader, open the ••• menu for a compact Off / Sharpen / AI row, or use the same control in Settings → Page sharpness. The choice is saved on the device as `cr.upscale` and defaults to Off. The top bar stays uncluttered; these are ordinary buttons, not a long-press. Home is unchanged.
- **Sharpen** is a fast, non-AI pass used when a page is shown larger than its source: a contrast-adaptive (edge-aware) sharpen, preferably a WebGL shader, with a CPU fallback. The result is cached on the page like an Inks bake, so turning back to it is instant.
- **AI upscale** runs on the device, in a Web Worker, at 2×. The model is [realesr-animevideov3](https://github.com/xinntao/Real-ESRGAN) (SRVGGNetCompact, anime and line art; BSD 3-Clause, © 2021 Xintao Wang). It is a 4× network; tiles are inferred at 4× and downsampled to a 2× canvas, with overlap, so iPad memory stays bounded. Inference uses [onnxruntime-web](https://github.com/microsoft/onnxruntime) 1.21.1 (MIT), WebGPU when available, otherwise wasm. The model and runtime are self-hosted under `vendor/upscale/` and `vendor/ort/` and cached by the service worker in a durable `upscale-assets-v1` cache (not the app-shell CORE list, so a first install stays small; they download the first time you turn AI on, then work offline). The current page is shown immediately (original or Sharpen), then crossfades to the AI version when it is ready. Neighbours (the next two or three pages) are prepared in the background at low priority, and that work pauses during a page turn, a scrub, or a drag of the Inks strength slider — v76/v77 turn smoothness is left alone. A tiny dot in the top bar shows that AI is working. Results stay in a bounded memory cache and in a separate IndexedDB (`cr-upscale`, size-capped, not the comics database). If WebGPU or wasm is too slow or runs out of memory, it falls back to Sharpen.
- Upscale runs first, then the Inks bake, so Inks, the strength slider, Width, 1 page, fold halves, 2-up spreads, and RTL all keep working. The scrub preview stays on the ordinary (non-upscaled) thumbnail.
- New suite `test/e2e_v78.py`.


## cr-v77 — 2026-11-30

- **A real page flip in two-page view.** In landscape 2-up, Swipe (the default) now turns the sheet over the spine like a book: the outgoing page lifts and rotates, its back — the incoming page that will land on the other side — shows as it passes the middle, and it settles on the other half. The new page sits underneath and is revealed as the sheet lifts. Subtle shading and a soft shadow on the pages below use precomputed gradients (opacity only, no live blur or box-shadow). Timing is still about 620ms, ease-in-out, and you can still drag the flip with your finger. Single-page turns get the same flip, with a dim, mirrored paper back. Width / Fit-width scrolling is unchanged. Paper curl is still the edge-peel style if you pick it in Settings. Home is unchanged.
- New suite `test/e2e_v77.py`.


## cr-v76 — 2026-11-30

- **Smoother page turns in two-page view.** Turning a page in landscape 2-up no longer lags mid-animation, in either Swipe or Paper curl, with Inks on or off. The previous and next spreads are drawn and decoded ahead of time (and Inks is baked on them when it's on), so the turn itself isn't spending time rendering the next pages. The animation only changes transform and opacity on composited layers — Paper curl keeps the same peel and shading, but it no longer encodes huge PNG textures in the middle of the turn, and the curl's blur is pre-drawn once. Non-urgent work (background page renders, scrub thumbnails, Inks anchor work) waits until the turn has finished. Timing and the look of single-page and Width views are unchanged. Home is unchanged.
- New suite `test/e2e_v76.py`.


## cr-v75 — 2026-11-30

- **Smoother opening cover grid.** The launch panorama (the few seconds of covers at app open) no longer stutters at a few points along the way. Cover thumbnails are decoded first, then the grid starts drifting, using only transform and opacity. Heavy startup work (saving the next launch's thumbnails, cover migration, date backfill, blank-page scan) waits until the animation has finished, and Home is held off-screen from painting until the covers fly out. The look, timing (~5 seconds, then the fly-out) and Home layout are unchanged.
- **A mix of issues, not the same cover twice in a row.** The grid uses each issue at most once when your library has enough unique covers (shuffled without replacement). The same file, or another file of the same series and issue number, counts as one issue. If there aren't enough unique covers to fill the grid, copies are allowed but never sit next to each other — including diagonally — and are spread as far apart as possible.
- New suite `test/e2e_v75.py`.


## cr-v74 — 2026-11-30

- **Page preview while scrubbing.** Dragging the page bar at the bottom of the reader shows a small thumbnail under your finger, floating above the bar and following the thumb (it stays on screen at the edges). The page number sits under the thumbnail, with no other label. Let go and the reader jumps to that page as the preview fades out. The preview is a low-resolution cached thumbnail, built in the background so the drag stays smooth; a placeholder shows until it is ready. It follows Inks (a light line-art look), RTL, Width / 1 page halves, and two-page spreads, and it slides away with the other reader bars. Home is unchanged.
- New suite `test/e2e_v74.py`.


## cr-v73 — 2026-11-26

- **Smoother Inks strength slider.** The thumb now follows your finger without hitching: dragging only updates a lightweight preview (a crossfade of pre-baked light, mid and dark versions of the page, or a contrast/brightness stand-in until those are ready). The full-quality bake runs after you release, or after a short pause, and is done in a background worker when the iPad supports it, then swapped in without rebuilding the page. The mid setting is still the same look as cr-v71 / cr-v72. Home is unchanged.
- New suite `test/e2e_v73.py`.


## cr-v72 — 2026-11-26

- **Inks strength slider.** When Inks is on, a small Light–Dark slider appears under the reader buttons so you can set how dark the line work is. The middle setting is the same look as cr-v71 (the v70 tone curve plus the line-work boost). Drag toward Light for something closer to the softer cr-v69 curve with little or no boost; drag toward Dark for blacker inks and a stronger boost. The setting is saved on this device (`cr.inksStrength`) and stays put the next time you open the app. The slider hides when Inks is off, and it slides away with the other reader bars. Pages are still processed once and cached; changing the slider redoes the visible pages after a short pause so dragging stays smooth. Home is unchanged.
- New suite `test/e2e_v72.py`.


## cr-v71 — 2026-11-25

- **Inks: thin line work is darker and sharper.** Lettering, balloon outlines, panel borders, hatching and figure contours that a scan leaves slightly gray (anti-aliased strokes) are pushed toward black, so words and drawings are easier to read. Broad mid-gray fills and whites stay as they were in cr-v70. The Inks button itself is unchanged. On iPad, each page is processed once when Inks is on, so Fit width scrolling stays smooth.
- New suite `test/e2e_v71.py` measures lettering and a gray fill on a scanned-lettering fixture (`Ink_Lines_01`).

## cr-v70 — 2026-11-25

- **Inks: only the blacks are darker.** Scanned solid ink (silhouettes, heavy shadows — input around 0.05-0.2, which v69 lifted to charcoal) now maps to near-black, so line work doesn't look washed. Mid-grays and everything lighter are unchanged from cr-v69. The levels table has 21 stops so the toe can blend back into the v69 curve by input 0.3.
- New suite `test/e2e_v70.py` measures a 0.12 ink patch (near black) and a 0.5 gray patch (same as v69).

## cr-v69 — 2026-11-24

- **Inks a bit darker.** Line art view is about 15% darker in the midtones and fills than cr-v68, so pages don't wash out, while black ink stays crisp and whites stay near white. Still much lighter than the old crush that hid line work on dark pages.
- Suite `test/e2e_v67.py` updated for the new levels curve.

## cr-v68 — 2026-11-24

- **1 page in Fit width is clearer, and looks like one page.** The reader top-bar button is now a "1 page" toggle, highlighted like Width when it is on (saved as `cr.fitSingle`, still off by default). It splits a wide scanned two-page sheet into halves and stacks them at full width, so you see one page at a time; the next half is below, not beside it. The same label is used for single-page landscape when Width is off. A suite with realistic 1.32 and 1.45 facing-page scans (`Facing_Pages_01`) checks that only one half is on screen. Page shapes are now read for fold comics too, so a book of scanned two-page sheets (which the app treats as fold-in-the-middle) still splits correctly in 1 page mode.
- New suite `test/e2e_v68.py`.

## cr-v67 — 2026-11-24

- **Lighter Inks.** Line art view still turns the page black-and-white, but the levels curve is gentler: black ink stays crisp, and dark color fills lift to mid and light-mid grays instead of crushing to black, so line work on dark pages stays visible. The CSS fallback is the same idea (less contrast, more brightness).
- **One page at a time in Fit width.** A wide scanned two-page sheet was showing both facing pages side by side at full width. The existing 1-up / 2-up button in the reader top bar now stays available in Width when the issue has a wide sheet (saved on this device as `cr.fitSingle`, off by default so spreads stay whole). 1-up splits each wide sheet down the middle and stacks the halves at full width, in reading order (RTL shows the right half first). Continuous scroll, the page counter and the scrubber count those halves. Narrow pages are unchanged. Home is unchanged.
- New suite `test/e2e_v67.py`.

## cr-v66 — 2026-11-24

- **Line art view.** An Inks button in the reader's top bar (saved on this device as `cr.inks`, off by default) turns the page crisp black and white, like an original art board — grayscale with a high-contrast levels curve, so inks stay sharp and fills don't go muddy gray. Tap it again to bring the color back. It works with Swipe, Paper curl and Fit width, and with the bag-and-board opening and the All Pages grid.
- **Artist filter on Timeline.** A Filter button on the Timeline tab opens a list of artists taken from the creator credits the app already has (pencillers and artists, sorted by name, with issue counts). Pick one to see only the issues they drew, in release order. Choose All artists to show everything again. Home is unchanged.
- **Find original art.** The long-press info sheet has a Find original art button that opens a ComicArtIndex search for that issue (series title plus issue number) in a new tab: `https://comicartindex.com/sales/?q=…`.
- New suite `test/e2e_v66.py`.
- The Animate button stays off the reader toolbar (cr-v65), including in the source build.


## cr-v64 — 2026-11-19

- **The reader bars get out of the way.** Tapping the comic page toggles the top and bottom bars (in Swipe / Paper curl the left and right edges still turn the page and the centre tap toggles; in panel view the centre tap toggles). Scrolling now hides the bars too: scrolling the issue in Fit width, a vertical scroll gesture on the page, or completing a page turn all slide them away, and a tap brings them back. This replaces the v63 note that a vertical scroll never toggles the bars. Also fixed: taps in Fit width never reached the toggle at all, because fit-width pointers are not tracked in the gesture map — they are now handled on pointer-up before that check.

## cr-v63 — 2026-11-19

- **Fit width.** A Width button in the reader's top bar (saved on this device as `cr.fitWidth`, off by default) stacks every page at the full screen width and lets you scroll down through the whole issue, like a webtoon. Turning it on keeps you on the page you were on; turning it off returns you there. The page counter and scrubber follow the scroll position. Pages lazy-load so long issues stay smooth. Swipe and Paper curl page turns work only when Fit width is off; a vertical scroll never turns a page or toggles the bars.
- New suite `test/e2e_v63.py`.



## cr-v60 — 2026-11-15

- **Paper curl on two-up, spreads, folds and half pages.** Landscape and spread turns no longer show vertical strip seams or garbled slices: each curl uses one shared page texture on overlapping, edge-hinged strips (transforms only, still sharp). During a two-up turn the neighbouring page stays visible. Portrait curl and Swipe are unchanged.
- Home overflow menus (reading-list ••• and others) now stay on screen, flipping above the button when there is not enough room below, so actions like Delete remain tappable.
- New suite `test/e2e_v60.py`.


## cr-v59 — 2026-11-15

- **Bag-and-board opening.** When you open an issue, its cover slides out of a clear collector's bag (drawn in the app, with a white backing board and a soft glare across the plastic) and then becomes the page you were on, or the first page. About one second, a tap skips it, and it never waits to start loading the comic. **Settings › Bag-and-board opening** is on by default (saved on this device); turn it off, or use Reduce Motion, to skip the animation.
- **Page turn style.** Settings has a Swipe / Paper curl choice, saved on this device. Swipe is the current turn and stays the default, unchanged. Paper curl bends the page from the edge like real comic paper, follows your finger, shows a soft shadow and a hint of the page's back, and finishes or snaps back depending on how far you dragged. Edge taps curl too. It works with single pages, two-page spreads, fold comics and half pages, and there is no curl while zoomed in. Reduce Motion falls back to Swipe.
- New suite `test/e2e_v59.py`.


## cr-v58 — 2026-11-02

- **Opening cover panorama now stays up about 5 seconds** from launch (was ~0.6 s), then the covers fly out in every direction from screen center (staggered, slight rotation, ~0.7 s, transforms only) revealing Home; plain fade with reduced motion. Home still loads underneath; tapping the panorama skips straight to the fly-out (also fixes tap-to-skip being ignored once Home had loaded). Cover snapshot saving unchanged from v57.

## cr-v57 — 2026-11-02

- **Launch panorama now shows your covers on the iPad.** Root cause: the cover snapshot was only written 5 s after launch (into `localStorage`), and a Home Screen app on iPad is usually closed or suspended by iOS before that timer fires, so the snapshot was never saved and every launch showed empty tiles.
- The snapshot is now saved ~1 s after Home is up, and again when the app is hidden or closed (`visibilitychange` / `pagehide`). Thumbnails are 120x182 JPEGs (quality 0.6) stored as ArrayBuffers in a separate IndexedDB database (`cr-splash`), not `localStorage` and not Blobs (Blobs in IndexedDB proved unreliable in WebKit). Decoding falls back from `createImageBitmap` to `<img>`.
- If no snapshot exists yet, the panorama reads the first 30 covers straight from the library in IndexedDB, so even the first launch after updating shows real covers. The old `cr-splash-v1` entry is still read once and then removed.
- Tested in WebKit at 1366x1024: no snapshot -> library covers; open, close after 2 s -> next launch shows the saved snapshot.

## cr-v56 — 2026-11-02

- **Faster launch, no blank screen.** Root cause: the service worker fetched the whole 822 KB page from the network on every launch (network-first, up to a 6 s wait) before anything ran, and Home only drew after the full library (all covers) was read from IndexedDB. The page is now served **cache-first** from the service worker and refreshed in the background (a new version still takes over via the existing update reload).
- **Cover panorama while loading.** Rows of random covers from your own shelf drift sideways on a dark background the instant the app opens, then fade into Home as soon as it's ready (shown at least 0.6 s; tap to dismiss). It uses ~30 small thumbnails saved on this device after each launch (`localStorage` `cr-splash-v1`); the very first launch shows a dark skeleton instead.
- Black page background set inline in `<head>`, so iOS never flashes white. Off-screen Home row covers lazy-load.
- Measured in WebKit (778-issue library, 150 ms / 12 Mbps network): first visible content 217–395 ms → ~50 ms; Home with covers on a cached launch 2.2–3.5 s → 1.4–1.6 s.

## cr-v55 — 2026-10-29

- **Animate page (Grok Imagine).** A new **Animate** button in the reader's top bar sends the page you're on to Grok. Grok (grok-4.3, vision) finds each panel and writes a cinematic plan for it: what happens, a motion prompt, the camera move, music and sound, pacing, and a 5–8 s length. The sheet shows every panel with its notes, the total length and the estimated cost, and today's spend against the $10 daily limit; nothing is made until you tap **Animate · $X.XX**.
- Each panel is cropped from the page and animated with grok-imagine-video-1.5-lite at 720p ($0.03/s + $0.01 per panel), three at a time. The player plays the clips in reading order with each panel's camera / music / pacing notes, a strip to jump between panels, and **Save** (share sheet, or download). Clips are kept on this device (IndexedDB `cr-anim`), so re-opening Animate on that page offers **Play** for free, or **Make New**.
- If Grok Imagine declines a panel (content rules) or a clip fails, that panel says so and the others still play; failed clips are not charged against the daily limit.
- **Passcode.** Settings › Animate page › Set Passcode. The server (Cloudflare Worker `cr-animate.djapps.workers.dev`) keeps the xAI key and only the passcode's salted hash; requests without the passcode are refused, 20 wrong tries locks it for the day, and spending stops at $10 a day (America/Chicago).
- On a two-page spread, Animate uses the left page.
- Server source in `server/worker.js`. New suite `test/e2e_v55.py` (mocked server at 4 sizes; `REAL=1` runs one real 2-panel test).

## cr-v54 — 2026-10-29

- **Creators list.** A Creators button in the Library bar (next to Sort) opens every writer, artist and cover artist on your shelf, with their roles and issue counts. Search by name and sort A–Z (by last name) or by Most issues. A row opens that creator's page.
- **Creator pages show roles.** Each cover is labeled Writer, Artist or Cover (or a mix), and the info sheet and the reader's Issue Info show a Cover row when known. A series page lists its main writers, artists and cover artists as tappable names under the carousel.
- **Credits from the file's own metadata.** On import, and the first time an older issue is opened, the app reads ComicInfo.xml (Writer, Penciller, CoverArtist) or the PDF's Author. These only fill roles the built-in list has no names for and never replace them. Cover artists come only from this metadata.
- **About this issue** (info sheet › About this issue, or the reader's Issue Info). It shows noteworthy facts (first appearances, deaths, key notes) and anything the creators said, plus what was happening in the U.S. and the world in the issue's cover month. Every item links its source (Marvel Database / DC Database / Image Comics Database / Wikipedia). Nothing is guessed: no source, no line. The built-in data (`src/notes-data.js`, made by `tools/gen_notes.py`) covers 776 of 778 issues. **Look up / Refresh** fetches the wiki page for new issues and saves it on this device.
- Left-edge swipe back on the Creators list, creator pages and About.
- New suites `test/e2e_v54.py`, `test/e2e_v54b.py`.

## cr-v51 — 2026-10-22

- **Home carousel matches the series pages again.** Home now uses the same CoverFlow as the series carousels in Library (it already shared the code; v46–v47 had added Home-only overrides). That means the classic look from v45 and earlier: a front-facing centre cover, side covers turned inward and tightly overlapping, and the glossy reflection fading underneath. The v46 "fit to the shelf" and v47 "pivot on the shelf line" overrides are gone. Home still shows every issue in release order, oldest first, looping, and the carousel is still sized so Home fits without scrolling with the spine shelf and Continue Reading.
- Suites v46–v50 updated for the reflection band (covers stay whole above the shelf, side covers tilted) instead of the old flush and level-corner rules. New suite `test/e2e_v51.py` (Home and series carousels share the same style).

## cr-v50 — 2026-10-21

- **Cleaner Continue Reading.** The “Continue Reading” heading, the count and the “p. N of M” line under each cover are gone (the row is still there, and VoiceOver still reads the page). Titles, progress bars and pins stay.
- Continue Reading covers are 25% smaller, and the Home carousel covers grow into the freed height (still whole, tilted, and level on the shelf).
- New suite `test/e2e_v50.py`.

## cr-v49 — 2026-10-20

- **Pin to Continue Reading.** Long-press a cover (on Home or in the Library) and choose **Pin to Continue Reading** to keep it at the front of the Continue Reading row, with a small pin badge. Pinned issues come first in the order you pinned them and stay there even after you finish them, until you choose **Unpin**. Everything else follows, most recently read first. Pins are saved with your other settings on this device.
- New suite `test/e2e_v49.py`.

## cr-v48 — 2026-10-20

- **Bigger Home carousel covers.** The carousel now grows into any spare height (portrait iPads had an empty band of about 80px under the shelf), so the shelf moves down and sits a normal section gap above Continue Reading. Covers stay whole, clear of the header, tilted, and level on the shelf; Home still fits without scrolling.
- New suite `test/e2e_v48.py` (also 834x1194 and 768x1024).

## cr-v47 — 2026-10-20

- **Home carousel covers now stand on the shelf in a line.** The side covers are turned and pushed back around their middle, and the 3D view was centred above the shelf, so the further a cover was pushed back the higher its bottom corners floated. The covers now pivot on their bottom edge and the 3D view is centred on the shelf line, so every cover's bottom-left (and bottom-right) corner sits level on the top of the shelf. The tilt, depth and overlap look the same, and covers stay whole.
- New suite `test/e2e_v47.py` (every visible cover's bottom-left corner within 2px of the others and of the shelf top, tilt kept, at 5 sizes).

## cr-v46 — 2026-10-20

- **Whole covers on the Home carousel.** The covers were being cut off at the top (under the header) and at the bottom (at the shelf) on iPad. They now always show in full, fitted to their real shape with nothing cropped, and still sit right on the spine shelf, clear of the header. The carousel size is worked out from the space available, so this holds on iPad landscape (including the 11-inch 1180×820), iPad portrait and iPhone.
- Continue Reading is more compact in landscape (smaller covers with the title, page and progress bar), so the carousel, shelf and Continue Reading all fit on the screen without scrolling.
- New suite `test/e2e_v46.py` (checks every carousel cover's full image is visible and not clipped, at 5 sizes).

## cr-v45 — 2026-10-19

- **Also on sale this month**, at the bottom of the end-of-issue page (both the “Next” card and the End page): a compact row of the other comics in your library with the same cover month and year as the issue you just finished, using the Timeline dates (set by you, looked up, built-in list, metadata, file name). A year-only date shows “Also on sale around 1987” with that year’s issues. Hidden when the issue has no usable date or nothing else is from that month. Covers open the issue; when more than fit, a “+N more” tile opens the full grid page (back returns to the reader).
- Coming back from an issue opened on a creator page now returns to that page.
- New suite `test/e2e_v45.py`.

## cr-v44 — 2026-10-18

- Home is now the carousel, the shelf and Continue Reading. The category rows (series and reading lists) are hidden behind **Settings › Show category rows on Home** (off by default; turn it on to bring them back exactly as before, including your arranged order).
- The shelf now has a spine for every reading list and a **Misc** spine for issues without a series, next to the series spines (Mini-Series included). A reading-list spine opens the list in its order (issues opened from it continue in the list); Misc opens the issues without a series. Library is unchanged.
- Without the rows, the shelf and Continue Reading spread to fill the screen, so iPad doesn't end in an empty band.
- Tests that expected the rows now turn the setting on first; new suite `test/e2e_v44.py`.

## cr-v43 — 2026-10-17

- Home: **Continue Reading** row directly under the spine shelf, above the series rows. In-progress issues (started, not finished), most recently read first, with the thin progress bar and “p. 12 of 24” under each cover; tapping resumes at the saved page. When a series’ most recently read issue is finished, its next unread issue joins the row (“Next · p. 1 of …”). Hidden when empty.
- Long-press an issue in the row › **Remove from Continue Reading**: hides it without touching its progress; it comes back if you read it again.
- Reuses the existing row/cover/progress components and the long-press sheet. The v1 single “Continue reading” card was removed in v7 and no code of it remained, so nothing is duplicated.
- New suite `test/e2e_v43.py`.

## cr-v42 — 2026-10-17

- **Creator credits.** The issue info sheet (long-press) and the reader's More › Issue Info show Writer and Artist (penciller) as tappable names. A name opens a dark, compact creator page: every issue in your library by that creator, grouped by series, oldest first; covers open the issue. Name variants are merged (Jim Lee / James Lee, John Romita Jr. / John Romita, Jr., Erik Larsen / Erik J. Larsen, Louise Simonson / Louise Jones, …). Built-in data (`src/credits-data.js`) covers 778 issues, 202 creators, from the Fandom comics wikis.
- **Home carousel in release order**, oldest → newest, with the Timeline's dates (yours > built-in/looked-up > file name > estimate); undated issues at the end; still circular (newest wraps to oldest). Opens on the issue you read most recently, otherwise on the oldest.
- Amazing Spider-Man ASM001–ASM012 (the "400's" folder) confirmed as Vol 2 (1999): dated Jan–Dec 1999 and credited. Undated issues in the library: 89 → 77.
- New suite `test/e2e_v42.py`.

## cr-v41 — 2026-10-17

- Timeline: **decade chips fixed.** Every chip now jumps to the first issue of its decade and stays lit. Root causes: (1) the scroll-spy ran on every frame of the smooth jump and called `scrollIntoView` on the chip strip, which in WebKit cancels the in-flight scroll of the grid — the jump stopped and the previous chip re-lit; (2) the jump offset used `offsetTop` (measured from the Timeline view, not the scroller), so it overshot by the bar height; (3) a decade near the end can't scroll to the top, so the spy re-highlighted the previous decade. Now the target is measured with rects, the tapped chip stays lit until you scroll the grid yourself, the strip is scrolled without `scrollIntoView`, the strip pans horizontally only and chips use `touch-action: manipulation`.
- Chips cover every decade in range; a decade with no issues jumps to the nearest one with a short note.
- **Built-in release list**: 766 issues of your Drive library dated from the Fandom comics wikis (series and volume matched by folder — e.g. Fantastic Four Heroes Reborn → Vol 2, X-Men (1991) → Vol 2, Wolverine → Vol 2). Used only when an issue has no date from you, the file, its metadata or an online lookup; dates you set by hand are never changed. Undated/estimated issues in the library: 855 → 89.
- New suite `test/e2e_v41.py` (touch taps on every chip at 4 sizes, after scrolling the strip and the grid, empty decade, built-in list vs manual dates).

## cr-v40 — 2026-10-16

- Timeline: **Back-issue bin** (button beside the rack). A longbox seen from slightly above — our own cardboard box and clear bags drawn with CSS — with bagged comics standing in a row, tops showing. Drag or swipe to riffle forward (120ms a card, momentum on a flick); the front comic lifts to show its cover; tap it to read. **Dig** shuffles a random handful from the whole collection in right after the front comic. Drawn from the full library, virtualized to a pool of 30 cards. Close button; Esc/arrow keys too.
- Rack screen: **Night at the comic shop** toggle (also in Settings; off by default, persisted). Dim shop and warm lamp glow from CSS gradients + vignette, as flat 2D layers beside the 3D scene (never inside the rotor — v37 lesson). The rack slowly auto-rotates when idle; touch pauses it and it resumes ~5s after the last touch. No auto-rotate with prefers-reduced-motion.
- **Rain sound** toggle (rack screen + Settings; off by default): soft rain generated with the Web Audio API (white + brown noise through high/low-pass filters). Starts only after a user tap; plays while the Timeline tab (list, rack or bin) is on screen; stops when leaving Timeline, opening a comic, or when the app is hidden.
- Home unchanged.
- Tests: new e2e_v40 (bin layout/riffle/momentum/Dig/tap-to-read/close, 2,000-comic virtualization, night toggle + persistence + Settings mirror, auto-rotate idle/pause/resume/reduced-motion, sign stable every frame while rotating, rain start/stop rules) at 4 sizes.

## cr-v39 — 2026-10-16

- Settings: "Keep screen awake while reading" toggle (off by default, stored in localStorage `cr.keepAwake`). When on, holds a Screen Wake Lock (`navigator.wakeLock.request('screen')`) only while the reader is open; re-acquired on `visibilitychange` when the app becomes visible again mid-read; released when leaving the reader or turning the toggle off.
- Unsupported browsers show a short note under the toggle (needs iOS 16.4+); no video fallback.
- Tests: new e2e_v39 (mocked wakeLock): default off, ≥40px target, acquire on open, drop on hide / re-acquire on show, release on close and on toggle off, nothing outside the reader, persistence, unsupported note — 4 sizes.

## cr-v38 — 2026-10-15

- Home: removed the "This week in… / On sale this month in past years" row and the "Recently Added" row (Arrange Categories now lists series and reading lists only).
- New 4th switcher segment: Home | Library | Timeline | Recently Added ("Recent" on narrow screens). Compact newest-first grid of every comic; tap opens the issue; scroll position kept across tab switches and reader round-trips. Re-renders only when the list changes.
- Home cover carousel is now circular: covers wrap around, so the first cover has the last ones to its left and flicks past either end keep cycling; momentum and snapping unchanged. With very few comics the list repeats so both sides stay full. Fixed DOM slots (±window) instead of one node per item.
- Tests: new e2e_v38 (replaces the v28 This-week suite): removed rows, 4-segment switcher fit (≥40px, no clipping/clash, below status bar), Recent order/open/scroll memory, 980-issue render time, carousel filled on both sides at load at 4 sizes, wrap past start, 2-comic repeat. e2e / v21 / v30 updated for the removed rows.

## cr-v37 — 2026-10-15

- Fix: rack header sign flickered while spinning (red "FOR ALL AGES" z-fighting with the white board). The sign is now one flat layer: board and lettering baked into a single SVG background, no child text layers, `transform-style: flat`, lifted 2px off the pole's plane (pole pushed back 1px).
- Audited the rest of the rack: pockets/covers/lips are flat children of each pocket; wings sit 3px behind pockets; base lives outside the rotor — no other coplanar 3D layers.
- Tests: e2e_v26 checks the sign is a single SVG layer, not coplanar with the pole (66 checks).

## cr-v36 — 2026-10-15

- Timeline rack redesigned after real spinner racks: fixed tilt direction — each comic's bottom sits in the wire pocket by the pole and its TOP leans OUT, cover facing out and tilted back.
- Cream/off-white wire frame, pole and base; tier wires on every wing; wire pocket lips at the bottom of each pocket; lower tiers overlap so issues behind peek out above.
- Two-line header sign "COMICS / FOR ALL AGES" (own text, no logos).
- Always-full/backfill, month logic, taps and performance unchanged.
- Tests: e2e_v26 adds tilt-direction and cream-frame checks (62 checks); screenshots renamed webkit-v36-rack-*.

## cr-v35 — 2026-10-14

- Spines: issue count and volume/years line removed (both still in the accessible label).
- Real-book look: subtly rounded spine edges, cylindrical shading (lighter centre, darker edges), thin raised accent bands near top and bottom. Glowing titles, v31 fonts and ≥7:1 contrast unchanged.
- Selection: tapped book slides up and tips toward the viewer (translateY + rotateX + scale, deeper shadow) over 220ms, then the volume opens (≤250ms). Skipped under prefers-reduced-motion.
- Tests: e2e_v30 updated for v35 (58 checks, incl. open-time ≤250ms and a mid-animation screenshot).

## cr-v34 — 2026-10-14

- Spines: cover-art panel removed (smart-crop no longer used for spines; stored crops dropped).
- Bigger books: shelf ~220px tall on iPad / ~165px on iPhone; spine width 50–90px scaled by issue count; 5px gaps.
- Titles: full names, large (fill most of spine width) with v31 per-series fonts; near-white accent tint (85% white mix) with soft dark glow on a near-black body; contrast ≥ 7:1; shrink-to-fit before truncation.
- Thin accent rule near the top; small issue count at foot; volume/years line only on spines ≥ 60px (light grey).
- Soft shelf lighting: subtle top-down gradient and faint shadow under books.
- Tests: e2e_v30 updated for v34 (57 checks).

## cr-v33 — 2026-10-14
- **Trade-paperback spines** (after David's reference photo): mostly dark spine body (the cover's colour, 90% toward black); the top ~28% is an art panel cropped from that volume's own first cover; big vertical title in the v31 per-series font in a bright accent colour from the cover (lifted toward white until it clears 5:1 on the body; ≥4.5:1 verified on a 4,913-colour sweep); smaller light subtitle line for volume/years; small issue count at the foot (no publisher logo).
- **Smart crop**: edge/contrast density on a 48px-wide grey copy, upper-centre bias; lettering bands (logo, tagline, credits: strong edges across most of the width) and the top band are down-weighted, so the panel shows art rather than the cover title. 5:4 crop, stored as a small JPEG.
- Sampled once per volume and cached in IndexedDB with the colours (resampled only if that cover image is regenerated).
- Taller, more uniform spines (170px iPad / 130px iPhone, heights within 4px); widths still 40–76px; long titles shrink to fit (min 11px) before ellipsis.

## cr-v32 — 2026-10-14
- **Sharper pages on iPad**: the per-page bitmap cap on iOS was 4.2 MP. That forced full-screen spreads (2732×2048 on iPad landscape) to 88% resolution and portrait pages on large iPads to ~93%, below screen × devicePixelRatio. Raised to 7 MP (well under the iOS 16.7 MP per-canvas limit); the total cache budget is still bounded (36 MP on iOS).
- Placeholders (a cached render from another size/orientation) are always upgraded: the exact-size render is re-requested if its job was dropped.
- Diagnostics: `__cr.srcRes(page)` reports the pixel size of the scan embedded in a page.
- Investigated Excalibur 006 pp.18–19: the soft left page is the file itself. Pages 11–18 embed their art as 329×499 images (≈50 ppi), the rest at 988×1500 (150 ppi). The reader renders both at full screen resolution; nothing in the app can recover the missing detail (a better scan is needed).
- New test e2e_v32.py: with an iPad/iPhone user agent (iOS caps on), every visible page's canvas backing ≥ CSS size × DPR after opening, turns, fast turns while renders are slow, jumps, the Rotate button and device rotation — both pages in 2-up included.

## cr-v31 — 2026-10-14
- **Spine typography**: each series gets a display face that evokes its genre (never a copy of a logo), from 8 bundled open-licensed fonts (fonts/README.md): Bangers (Spider-Man-style comic), Bungee + italic skew (X-Men blocky), Luckiest Guy (Fantastic Four heavy retro), Cinzel Decorative (Batman / Hellboy / Sandman gothic serif), Creepster (horror), Orbitron (sci-fi geometric), Black Ops One (military/war), Permanent Marker (indie). Unknown series get a deterministic varied fallback. Letter-spacing per face; Latin subsets (~150 KB total), cached by the service worker.
- **Full names on spines**: ASM → Amazing Spider-Man, UXM → Uncanny X-Men, FF → Fantastic Four, TMNT, JLA, GotG, TEC and more (small alias map; Library names unchanged).
- **Contrast**: ink is a tint of the spine colour when it clears 5:1, else white or black (which always clears 4.5:1), plus a thin opposite-colour stroke/shadow. Tested on every spine and on a 4,913-colour sweep including mid-tones.

## cr-v30 — 2026-10-14
- **Shelf of volumes on Home**, directly under the carousel (above "This week in…"): one book spine per series/volume exactly as grouped in Library (Move to Series choices included), standing on a minimal dark wooden shelf.
- Spine colour = dominant colour of the volume's first cover; text ink (white or near-black) picked for ≥4.5:1 contrast. Vertical title plus a second line with volume number and year range from Timeline dates (e.g. "Vol 2 · 1991–92").
- Thickness grows modestly with issue count (40px minimum tap target, 76px cap); slight height variation for a real-shelf look.
- Native horizontal scroll with momentum when the shelf overflows.
- Tap a spine: it slides out (200ms; instant with Reduce Motion) and opens that series' issues.
- Compact: ~176px on iPad, ~142px on iPhone. Colours are sampled once per volume and cached in IndexedDB (on the comic record); no other background work.

## cr-v29 — 2026-10-13
- **Two-page spreads**: wide pages (width/height > 1.2) are detected when a comic opens (page shapes read once, remembered).
- **Landscape**: a spread is its own page, shown full screen; it never pairs with a neighbour (2-up pairing resumes after it). Page turns between a pair and a spread turn as one sheet.
- **Portrait (iPad/iPhone)**: a spread is fitted to the full width, centred vertically on black — not shrunk into a page slot or split. Pinch zoom with sharp re-render.
- **Rotate** button (40px, bottom-right, only on spreads in portrait): rotates the spread 90° inside the view to fill the portrait screen (web apps can't force device orientation); tap again to undo. Pinch zoom works rotated; turning the page or entering panel view returns it upright.
- Panel view works on spreads.

## cr-v28 — 2026-10-13
- **"This week in…" row on Home** (first row under the carousel, same row style): your issues released this week in past years, newest year first; each tile shows its year (and day when known). Tap to read.
- Uses Timeline release dates in this order: set by you > looked up online > embedded metadata > file name. "≈" estimates are never used.
- Most dates are month-level: when no exact-day match falls within ±3 days of today, the row falls back to this calendar month and is titled "On sale this month in past years". Hidden when nothing matches.
- Computed when Home is drawn (at open / after changes); no background task.
- Exact days are now kept from ComicInfo `<Day>` and full ISO XMP dates (a "-01"/Day 1 placeholder stays month-level).

## cr-v27 — 2026-10-13
- **Timeline is a tab**: top control is now Home | Library | Timeline. The Timeline tab shows the compact grid inside the normal app chrome, with decade chips, issue count and the spinner-rack button in a solid sub-bar; year labels still open that year's rack. The app still opens on Home.
- Removed the Timeline bar under the Home carousel; Home rows sit directly under the carousel again.
- Segmented control buttons are 40px tall. On iPhone (≤440px) the segments narrow and the Library "Select" button becomes a 40px icon so everything fits at 390pt with no overlap.

## cr-v26 — 2026-10-12
- **Spinner rack rebuilt to look like a real one**: tall, narrow white wire rack on a chrome pole with a round white base and a plain "COMICS" sign; 6 wings × 8 tiers of angled wire pockets fanned around the pole, covers leaning back and overlapping down each wing, several wings visible at once; fills ~90% of the screen height. Spins around the pole (60° steps, momentum, reduced motion respected). Every pocket's transform is computed per frame, so it renders the same even where nested 3D is flattened.
- **Always full**: all 48 pockets filled, nearest dates first (outward from the chosen month, then undated issues); issues repeat only when the whole library is smaller than the rack (shown as "repeats to fill").
- **Timeline compacted**: one continuous grid, oldest → newest, no per-year sections or sticky headers; a small year label on the first issue of each year (tap it for that year's rack), decade chips, and a rack button in the bar.
- **Online release-date lookup** (manual only): Settings → *Look Up Release Dates…* (issues with unknown or ≈ dates) and *Look Up Online* in the Release Date sheet. Source: Fandom comics wikis (Marvel / DC / Image / Dark Horse Databases) via the public MediaWiki API — keyless and CORS-enabled, verified from the app in WebKit. Results are saved with source "online"; dates you set by hand are never changed. When several volumes match and nothing says which, it lists them for you to pick instead of guessing.
- **Fix: volume-aware estimates.** The built-in table only knows each title's first volume, so it no longer estimates when the series/file says Vol 2+ / v2, a relaunch ("Heroes Reborn", "Rebirth", "New 52"…), or a start year like "(1996)" that doesn't match. Those stay Unknown for the online lookup, which also matches by volume/start year (e.g. Heroes Reborn *Fantastic Four* #3 → Vol 2, Jan 1997). Estimates are computed live, so existing ≈ dates are re-evaluated immediately on upgrade; embedded dates are re-read once (DATE_V 2).

## cr-v25 — 2026-10-12
- **Spinner rack**: each year section of the Timeline has a 40px rack button. It opens a full-screen CSS‑3D wire spinner rack ("On the racks · Mar 1984") holding your issues dated within ±2 months of that month (the year's median issue month), widened step by step up to ±6 months when fewer than 6 issues fall inside; the window is shown under the title.
- 4–8 sided rack (by issue count), 4 tiers × 2 wire pockets per side, top sign, pole and base; original drawn wirework only, covers are your own.
- Drag/swipe spins with momentum and settles on a face; ‹ › spin buttons and arrow keys turn one face; tapping a side pocket turns it to the front. Prev/next month arrows move the window; empty months say so.
- Tap a front cover: it pulls out of the pocket (animated) and opens in the reader; closing the reader returns to the rack. A second tap during the pull-out is ignored.
- Reduced motion: no momentum, no pull-out animation, instant face changes.
- Faces turned away are hidden and depth-ordered in JS (robust on WebKit); spin runs on one transform per frame.

## cr-v24 — 2026-10-12
- **Timeline**: every issue arranged by original cover/release date, oldest first, with sticky year headers, decade jump chips (highlight follows scrolling) and an "Unknown date" section last. Tap an issue to open it; closing the reader returns to the Timeline. Compact **Timeline** entry on Home under the carousel, showing the year range.
- **How dates are found** (first match wins): date you set by hand → embedded metadata (ComicInfo.xml attached to the PDF, XMP `prism:coverDate` / `prism:publicationDate`, Info Year/Month) → year in the file name/title (`(1983)`, `(Mar 1984)`, `(1983-04)`) → built-in offline table of well-known series (estimated from #1's cover date + monthly cadence, shown with ≈) → Unknown. PDF CreationDate/ModDate are ignored (they're scan/export dates).
- **Release Date…** in the long-press sheet: set month (optional) + year, or go back to Automatic. Stored in IndexedDB (DB v3, new `overrides` store, keyed by file) so it survives delete + re-import and Drive re-sync.
- Comics imported before v24 get their embedded dates read once in the background.

## cr-v23 — 2026-10-10
- **Multi-select** on the Library and series pages: **Select** in the top bar, tap covers to check, Select All / Select None, live count; solid black selection bar with 40px+ targets (compact labels on iPhone).
- **Move to Series…**: pick an existing series or create a new one with a name and optional volume (e.g. “Uncanny X-Men” + 2 → “Uncanny X-Men Vol. 2”). Moved issues keep progress, reading lists, blank-page and panel caches; Home rows, series carousel and issue order update; an emptied series disappears (its open series page follows the comics).
- **Manual series overrides** are remembered per file (Drive id, or file name + size), so a re-import or Drive re-sync keeps them instead of re-grouping by folder/file name. Rename/Merge and the Edit sheet now record overrides too.
- **Remove from Series** returns comics to automatic grouping and drops the override.
- Fix (WebKit): tapping Move while the name field had focus could lose the tap.

## cr-v22 (Oct 9, 2026)
- **The app always opens on Home.** Before this, the last tab was saved on the device (localStorage `cr.tab`), so reopening the Home Screen app landed on Library if that was the last tab you used. The tab is no longer saved, and the old saved value is ignored and cleared.
  - Opening the app fresh, reopening it, or restoring it from the back-forward cache all land on Home at the top: no series page and no search.
  - An unknown or stale address (for example, a deleted comic) is cleared and Home is shown.
  - Switching tabs during a session works as before. Closing a comic you opened from Library still returns you to Library.
  - Reloading the page while reading still reopens that comic, with Home underneath it.

## cr-v21 (Oct 9, 2026)
- **Guided panel view.** Double-tap a panel and the page zooms smoothly until that panel fills the screen. Everything else is dimmed.
  - Swipe, tap the edges, or use the arrow keys to move to the next or previous panel. Panels go in reading order: rows top to bottom, then left to right, or right to left in RTL mode. After the last panel, the next page opens on its first panel.
  - Double-tap again, or tap **Full Page**, to see the whole page. Pinching switches to normal free zoom.
  - Panels are found on the device by detecting the white or black gutters between them. Pages with no gutters (splash pages) are split into thirds. Each page's panel boxes are saved with the comic.
  - Works on half pages of fold comics, on the full sheet in landscape, and on 2-up spreads.
  - The setting is under Settings → Guided panel view and is on by default.
- **Sharp zoom.** Once a pinch, pan or panel zoom settles, the part of the page you can see is redrawn from the PDF at screen resolution × zoom. Text stays crisp even at 6×. Old redraws are cancelled, the size is capped for iPad memory, and the sharp copy is discarded when you zoom back out.
- **Reading lists.** You can make named reading orders, such as "Inferno", that mix issues from any series.
  - Add a comic by long-pressing it and choosing *Add to Reading List…*, or from ••• in the reader.
  - Each list gets its own Home row with progress ("3 of 8"). Tap the row title to rename the list, drag ≡ to reorder it, or remove comics.
  - A comic opened from a list shows the list's next comic on its end card ("Next in Inferno"), instead of the next issue in the series.
  - Lists are stored on the device in IndexedDB.
- The reader top-bar buttons are now 40 px tap targets.

## cr-v20 (Oct 8, 2026)
- One cached blank-page pipeline:
  - A strict detector for black pages, such as a black "TM & ©" page.
  - Nearly white pages are detected only on neutral paper.
  - Scanning runs in the background.
  - *Skip blank pages* can be set globally and for each comic.
- Fixed: the first service-worker install no longer reloads the page, which used to cut off a first import.

## cr-v19 (Oct 6, 2026)
- Redesigned the next-issue card: its caption sits above the cover, and the card is its own page.
- Near-blank pages are skipped. Added a cache bypass for index.html.

## cr-v14
- Added a next-issue card at the end of a comic, and a Kindle shortcut on series pages (the shortcut was removed in v19).

## cr-v13
- Fixed a flash after a page turn and a 1 px seam in the middle. The series page was simplified to a back chevron, and Rename/Merge moved to the ••• menu and Settings.

## cr-v12
- Fold comics in portrait show half pages. Series-page carousels are in strict issue order.
