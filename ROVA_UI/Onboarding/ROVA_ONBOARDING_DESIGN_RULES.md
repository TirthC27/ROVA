# ROVA — Onboarding Design & Motion Rules

**Status:** Visual direction approved · 17 December 2026  
**Scope:** Three introductory onboarding pages for Android. Authentication and permission setup follow; their visual layouts are not finalized in this document.

## 1. Non-negotiable visual direction

- Use the approved motion-graphics concept: illustrated travel scenes, organic shapes, dot-matrix accents, crisp outlines and dotted routes.
- Combine Nothing-inspired technical typography with ROVA's warm café palette. Preserve ROVA's original identity; do not clone another app.
- No real destination photographs, photographic collage, photorealistic backgrounds, 3D clay objects, heavy gradients or scrapbook effects.
- Do not show screenshots, cards or simulated interfaces from the main app as introductory artwork.
- Use flat, animation-ready illustrations with distinct foreground, background, route, marker and accent layers.
- Use the existing approved ROVA wordmark/brand asset; the spaced uppercase wordmark in the reference is a styling cue, not a replacement logo.

## 2. Color and typography

| Token | Color | Usage |
|---|---|---|
| Warm ivory | #FAF3E7 | Primary background |
| Blush | #F5E9E6 | Secondary surfaces and soft accents |
| Espresso | #432719 | Text and illustration outlines |
| Terracotta | #BD623E | Route markers and brand accents |
| Deep terracotta | #A9433E | Primary button when stronger contrast is needed |
| Sage | #8C9572 | Illustrated foliage and quiet-area accents |
| Dusty teal | #80ABA7 | Water and map details |

Sage and dusty teal are proposed illustration-specific tokens; reuse the closest existing brand tokens if already defined in the app.

- Use a regular-weight technical monospace family matching the approved ROVA Plus design (IBM Plex Mono is a suggested implementation candidate, not a confirmed font asset).
- Avoid oversized, thick, chunky typography and excessive letter spacing in body copy.
- Use natural line wrapping at narrow widths. Keep the headline to at most two lines when possible; respect system text scaling.
- Ensure readable contrast, including button labels. Do not communicate a state solely by color.

## 3. Shared layout

1. Header: approved ROVA wordmark left, **Skip** right.
2. Main area: one large, uncluttered illustrated scene with motion.
3. Copy: one headline and one short supporting sentence, left aligned.
4. Footer: three progress indicators and a circular terracotta next-arrow button.

No bottom app navigation, subscription pitches, forms or extra decorative labels. Keep system bars and safe insets respected. Use a consistent layout across all three pages. Suggested starting values: 24 dp horizontal padding, 44–56 dp next button and at least 48 dp touch targets. Illustration region should occupy roughly 50–60% of usable height; adapt for compact screens. The reference is a composition guide, not a fixed pixel layout.

## 4. Approved page content and choreography

### Page 1 — Quiet Nearby
**Headline:** Escape the crowds.  
**Body:** Find quieter places with live crowd insights.

- Two illustrated coastal scenes connected by a dotted path: a crowded beach with umbrellas and a peaceful beach with a single visitor.
- Animate a location marker along the route from the crowded scene to the quieter scene.
- Add gentle looping wave motion and a subtle emphasis around the destination.
- Make the first progress dot active.

### Page 2 — Discovery
**Headline:** Go beyond the obvious.  
**Body:** Discover hidden gems and local experiences.

- Three organic illustrated destinations: a waterfall, a local market and a tucked-away cove.
- Reveal the destination cutouts sequentially, connect them with a dotted route and softly pulse the location marker.
- The motion should communicate discovery, not suggest that every illustrated destination is a real or verified listing.
- Make the second progress dot active.

### Page 3 — Offline Maps
**Headline:** Offline. Never lost.  
**Body:** Download maps and explore without internet.

- Illustrated folded map, simple mountains, a winding route, location pin and signal-off symbol.
- Unfold the map; progressively reveal the route, fade the network indicator into its disconnected state, and let the location marker continue moving.
- Make the third progress dot active.
- The next arrow advances to authentication/getting started.
- The headline is brand copy, not a safety guarantee; downloaded coverage and GPS availability still matter.

## 5. Motion specification

Recommended implementation: Rive or Lottie with locally bundled, independently authored art layers; do not use a flattened screenshot as an animation. The approved mockups are static keyframes, not ready-to-use animated files.

- Prefer transform, opacity, stroke/path reveal and lightweight shape animation.
- Proposed timing: 2.5–4 seconds per looping scene, 200–350 ms page transitions, subtle easing and no distracting bounce.
- Keep the text, header, progress dots and controls stable while the artwork animates.
- Animate only the current visible page. Pause when the app is backgrounded or the page leaves composition.
- Respect reduced-motion settings using a static keyframe or simple fades.
- Avoid automatic page advancement: swipe, next and skip remain user-controlled.
- No sound, flashing, forced wait or animation-dependent progress.

## 6. Low-friction onboarding behavior

- Three skippable introductory pages. Skip takes the user directly to account entry; no hidden additional welcome steps.
- Proposed account entry: Google sign-in, email sign-in, or guest access. Ask only for account email/identity and display name when necessary. Photo is optional.
- Present one consolidated permission explanation before individual native Android permission prompts. Ask location for nearby and navigation functionality; notifications are optional.
- Crowd heatmap data contribution is a distinct, optional consent; never equate device location permission with consent to upload location samples. Clearly describe actual collection, aggregation and retention behavior and offer a way to revoke consent.
- No contacts, microphone, Bluetooth/nearby-device or background-location request for this scope. Use the Android photo picker for user-selected photos and request direct camera access only when needed.
- Respect denied permissions and allow browsing using manually selected areas; prompt again only in a relevant context.
- No compulsory Plus offer, payment information, phone number, demographics or travel questionnaire.
- Persist completion locally so the intro does not appear every launch; allow replay from settings if desired.

## 7. Scope guardrails

- Real-time crowd insights, quieter alternatives, community footprints and offline maps/navigation remain free.
- Local Awareness is limited to five insights per state/equivalent region for free users, without manual refresh; Plus removes this limit. Critical safety information is free.
- Crowd predictions, hidden nearby gems and advanced 3D terrain are Plus features. Never imply the hidden-gems feature is free through the introduction.
- Do not reintroduce trekking or any group-travel/location-sharing feature.

## 8. Acceptance checklist

- [ ] Three distinct pages match the approved illustration and technical typography direction.
- [ ] No photographs or actual app-screen screenshots appear.
- [ ] Headline, body, progress dots and buttons align consistently.
- [ ] Swipe, next and skip work without waiting for an animation.
- [ ] Animations play offline from bundled assets; reduced-motion and static fallback work.
- [ ] Text is readable across display sizes and font scaling; no clipping or overlap.
- [ ] Intro can be completed without granting optional permissions or paying.
- [ ] Permissions, denial paths, guest behavior and returning-user behavior are tested.
- [ ] ROVA wordmark uses the actual approved brand asset, and no removed features appear.

The approved visual concept is binding; proposed font file, exact dp values, timing and animation engine are implementation recommendations to validate on-device. Do not change the visual direction without approval.
