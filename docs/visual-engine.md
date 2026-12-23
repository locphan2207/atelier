# Visual Engine Specification (`engine/`)

## 1. Why 1-Point Perspective `1/z` Math Beats Naive AI Video

On a straight receding boulevard, the viewing angle to any vehicle or pedestrian walking along a vanishing ray stays constant—only its screen position and scale change with depth `z`:

$$u(z) = \frac{1}{z}, \qquad (x, y) = \mathbf{p}_{\text{VP}} + (\mathbf{p}_{\text{bottom}} - \mathbf{p}_{\text{VP}}) \cdot u(z), \qquad h = h_{\text{ref}} \cdot u(z)$$

When depth `z` decreases linearly over time ($z(t) = z_{\min} + \big((z_i - v t) \bmod z_{\text{span}}\big)$):
1. **Far away (`z` large, `u` small):** Vehicles & walkers emerge tiny out of the distant glowing twilight mist and move slowly in screen pixels.
2. **Approaching (`z` shrinking, `u` growing):** They smoothly accelerate in screen space and grow larger in exact pinhole perspective.
3. **Exiting foreground (`z → z_min`, `u > 1.35`):** Every vehicle drives completely past the bottom edge of the frame before wrapping—**zero mid-street disappearing, zero crossfade ghosting, zero collisions**.

## 2. Exact Periodicity (Zero-Dissolve Seamless Loops)

For a lane with `N` sprites evenly spaced by $\Delta z = z_{\text{span}} / N$, advancing the lane by an integer multiple $k \cdot \Delta z$ over the loop duration $T$ guarantees that frame $0$ and frame $F$ match identically (provided $k$ is a multiple of the sprite palette length when cycling colors/models).

Example (`T = 20.0s`, `z_span = 10.80`):
- **Tram rail:** 5 trolleys ($\Delta z = 2.16$), advancing $k = 2$ slots per 20s → calm foreground cruise (~130 px/s), exact repeat every 20s.
- **Road lane:** 8 vintage vehicles cycling 4 distinct models (Royal Blue Sedan, Holiday Delivery Van, Cream French Sedan, Classic Parisian Taxi; $\Delta z = 1.35$), advancing $k = 4$ slots per 20s → cars gently pass trolleys with zero collisions and exact loop-seam repeat every 20s. Additional cutouts (Burgundy Coupe, Festive Vintage Bus, Horse-Drawn Carriage) are bundled and available via presets.
- **Sidewalk walkers:** Left sidewalk vanishing ray (`z_span = 9.50`, 9 slots cycling 3 distinct winter walkers—strolling couple, gentleman in camel overcoat, lady in crimson coat—advancing $k = 3$ slots per 20s) with smooth loop-seam-periodic vertical stride bob (`0.5 + 0.5 * sin(2π · steps · t + φ_slot)`), soft foot shadows, and headlights strictly disabled (`has_headlights = false`).

## 3. Multi-Vehicle & Walker Asset Matching Rules

- **Tram / diagonal right rail:** Elevated 3/4 front-left angle facing down-right along the rail ray.
- **Left road lane (closer to vanishing ray):** Steep elevated ~85% front-on angle (showing full grille, both round glowing headlights, windshield, snowy hood/roof, and ~15° side peek) so cars, delivery vans, Parisian taxis, buses, and horse-drawn carriages point dead-straight down the lane rather than crabbing sideways.
- **Sidewalk walkers:** Elevated front/rear three-quarter strolling silhouettes in vintage winter coats, scarves, and hats, painted in the exact same thick impasto brushwork with compact soft ground shadows and no headlights.
- **Chroma-key protection (`engine/chroma.py`):** Border-flood-fill extraction prevents punching holes through dark evergreen wreaths or forest-green car paint; interior windshield green spill is replaced with cozy dark warm-amber glass.

## 4. Shining House Lights, Tree Sparkle & Atmosphere (`engine/atmosphere.py`)

- **Christmas tree sparkle:** Bright bulbs inside `tree_box` are partitioned into 16 spatial clusters with dual inner/outer fairy-light halos, a warm champagne/gold/ruby-amber festive palette, and independent integer-harmonic twinkle curves, plus a crisp 4-point treetop star glint with soft golden halo.
- **Shining house & shopfront lights:** Warm luminance mask (`R - B` warmth × brightness, excluding the tree box) uses a two-tier bloom—a crisp warm-golden window core plus a wide soft amber atmospheric halo—split across 4 out-of-phase zones so windows and brass streetlamps glow warmly without dropping dark (default `window_glow_intensity = 1.50`, slider range `0.0–3.0`).
- **Chimney smoke:** Periodic curling translucent puffs rising from exact chimney coordinates into the midnight sky.
- **Depth-sorted 3-plane snow:** Far & mid flakes render **behind** all vehicles and walkers; near & soft bokeh flakes render **in front** of them.
- **Optional slim gilded frame:** Disabled by default (`frame.enabled = false`) for clean full-bleed TV art; when enabled, composites a ~3% antique gold frame with green despill and an asymmetric overhead gallery inner drop shadow.
