# Display size and accessibility

`MainActivity` wraps the app shell and navigation graph in `RovaTheme`. The theme supplies
one Compose density for all four landscape and appearance combinations. On the built-in
default display it uses Android's [stable logical DPI](https://developer.android.com/reference/android/util/DisplayMetrics#DENSITY_DEVICE_STABLE)
divided by Android's reference DPI. This uses the manufacturer's device calibration as a
proxy for physical screen size. The theme passes through the live font scale so Compose
can apply the platform's text scaling rules. Ordinary Display Size changes therefore
have less effect on ROVA's controls, including for people who use that setting for
accessibility. Android magnification remains available.

Use layout constraints for content and `RovaTheme.windowSize` for whole-window
breakpoints. The latter converts the current [window dimensions in pixels](https://developer.android.com/reference/kotlin/androidx/compose/ui/platform/WindowInfo#containerSize())
through the same density. A wider screen, rotation, resolution change or split window
can legitimately change the layout. Continue using Compose insets for system bars,
cutouts and the IME. Hit testing uses the rendered coordinates without another scale
transform. Native maps and photo gestures retain their own zoom handling.

Android's stable DPI is a device constant. It may be approximate on foldables, unusual
OEM configurations and devices with switchable resolutions. Other displays, unattached
views and invalid baselines fall back to the platform density. Android controls system
UI, native views and resource selection. Their sizes can still follow Display Size,
which can also change the amount of usable space. No system settings or Android
resources are mutated.

## Regression coverage

`RovaDensityTest` checks ordinary zoom, independent font scaling, different devices,
window sizes and fallback behavior. `RovaWindowTest` measures a Compose control and
checks the window breakpoint after a density change. `ExploreContentTest` checks that the field is gone
in all four themes and that the area picker, destination search icon and referral
action still work. The icon keeps the existing route into dedicated destination search.
For visual checks, compare the same device and resolution across display preferences,
then vary the window width and font scale separately. Verify keyboard-open forms,
gesture insets, artwork taps and popover anchors on a running device.
