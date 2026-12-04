# Ek Chalk floor in L1007

The five flat floor plates in L1007 use the web parquet's colour and roughness maps. The 15 stair treads and the standard three-stave parquet in Hus L keep their previous paths. The original L1007 floor had no texture maps and its Unreal material used a synthetic `Grain` term at 210 rad/m (about 30 mm). The same dominant band appears in the archived Linux CPU Vulkan/FXAA captures and the current Windows Hög/TSR baseline. Temporarily setting Grain to zero in Windows reduced the narrow pattern and preserved plank-scale structure, but left both some residual pattern and an unnaturally flat finish.

## Matched Windows game captures

Unreal 5.8.4 D3D12, Hög, VSM, Nanite and TSR 4 at 100%. The living room was measured on 21 June 2026 at 14:00 with no point lights. The upstairs view was taken at 22:00 with 62 point lights. Both share a horizontal FoV of 104.504864°. Images straight from the stock game viewport are 1440 × 810. The source web images use the corresponding cameras at 640 × 360. The combined map passed the parquet and Silvia stock game probes, each 1/1 and exit zero. The eight parquet PNGs and eight Silvia PNGs passed full chunk CRC checks. The representative comparison includes the stock updated material and the temporarily restored legacy material in each room.

| Camera | Web | Unreal legacy | Unreal source textures |
| --- | --- | --- | --- |
| Living room, day | [Original JPG](web-living-room-day.jpg) | [Original PNG](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/92b11c46a33cf0e14dddec66269db369d2c91300/docs/verification/2487/living-room-day-legacy.png) | [Original PNG](living-room-day-stock.png) |
| Upper floor, evening | [Original JPG](web-upper-floor-evening.jpg) | [Original PNG](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/92b11c46a33cf0e14dddec66269db369d2c91300/docs/verification/2487/upper-floor-evening-legacy.png) | [Original PNG](upper-floor-evening-stock.png) |

Before taking the captures, the running game verified all five material slots and the unchanged Hus L control. It read back the separate imported textures, colour sRGB true at 324 × 1200 and roughness sRGB false at 162 × 600, with 1.08 × 4 m repeat and the 0.70 roughness and 0 metal factors. Neutral material copies and restore controls kept external RGB error at or below 1.384 of 255.

## Pattern and joint measurements

The original four fixed floor regions and frequency metric are retained. The candidate moves the dominant peaks from 206–214 to 68–72 rad/m. At 210 rad/m the total absolute amplitude does not meet the earlier 70% reduction criterion and rises in the first lower field. The independent phase registration below explains the discrepancy without changing the criterion.

| Fixed region | Absolute at 210, legacy → source | Relative 210 power, legacy → source | Source-phase coherence at 210, legacy → source | Absolute outside the source phase, legacy → source |
| --- | ---: | ---: | ---: | ---: |
| Living room 1 | 1.290 → 1.537 | .090 → .063 | .546 → .995 | 1.081 → .149 |
| Living room 2 | 1.627 → 1.259 | .194 → .048 | .266 → .992 | 1.569 → .163 |
| Upper floor 1 | 1.246 → .855 | .219 → .048 | .361 → .986 | 1.162 → .143 |
| Upper floor 2 | 1.233 → 1.026 | .201 → .075 | .322 → .979 | 1.167 → .209 |

The phase comparison projects the pixels onto the floor plane at the recorded camera and samples the actual source PNG bilinearly at its world UV and repeat, with zero fitted offset. It locally detrends the source and image luminance before the comparison. The raw source projection follows the source finish more closely across all four fields than the legacy material. The new image agrees with the exact source UV orientation and the registered plank joints. The new image's energy near 210 follows the sixth harmonic of the physical 18 cm board pattern. The unrelated remainder at that frequency falls by 82–90%, which agrees with the visible plank edges and staggered end joints in the two rooms. Tilly’s wood and room lighting remain separate tracked differences. The original Linux CPU Vulkan case establishes that the old pattern crosses renderers. The post-change game proof covers Windows D3D12 Hög. [Tilly’s wood and lighting](https://github.com/solwation/lunden-3d-apartment/issues/2486)

## Combined import and release export comparison

The first diagnostic used the official export before Silvia. The final candidate used the published Wäst and Silvia baseline `99a73ead` from [Unreal export 47411872456](https://github.com/solwation/lunden-3d-apartment/actions/runs/47411872456). All 23 official GLBs were byte-identical to the Silvia export. The private overlay added the two exact PNGs already proven by the scoped export and changed five material bindings. The original binary prefix, 2,655 untouched L1007 nodes and 22 sibling GLBs were byte-identical. The L1007 copy retained both corrected Silvia accessor hashes, its shade binding, the actual two-triangle west ceiling strip metadata and the east wall metadata.

The private native chain ran 17 stock processes with zero errors, from the targeted L1007 import and its separate cold check through ordinary level composition. The read-only cold wall check reopened the actual compiled graph and resolved both the Blueprint template and the live level binding. It verified the original four-triangle east shader prefix and both west triangles with the cloth depth test. The separate Silvia game replay confirmed all eight control states, including the actual wall switch, power interruption and unaffected patio glass. Its 957 pre-registered copper pixels were 96.53% of web luminance by day and 98.00% in the evening with return drift at most 0.0003. [Silvia day](silvia-day.png), [Silvia evening](silvia-evening.png)

The initial staged 6,644 Generated packages all matched the frozen donor hashes. The L1007 rebuild made 2,627 expected replacements and 37 additions with no removals. The additions were three imported floor files, 31 stock-generated round-rug options from unchanged source swatches, and three ordinary Silvia material instances. The 295 authored files remained byte-identical. After the two game probes, all 6,681 Generated files and all 295 authored files retained their pre-play hashes.

The final main export from `2cde1d77` passed the 24-file, 10,053-node, 380-source check. All 22 GLBs outside L1007, including both tap-water zones, are byte-identical to the earlier official archive. In L1007 only the five parquet bindings changed, and all 2,660 nodes semantically match the tested import. The two Silvia streams and binding, East and West AO, and the rest of the site metadata are identical. Measurements add the parquet entry. The first official raw export exposed a shift in the seeded water-canvas sequence. Isolating the new material's UUID allocation restored both tap zones byte for byte. [Final export](https://github.com/solwation/lunden-3d-apartment/actions/runs/47417346606), [Pages](https://github.com/solwation/lunden-3d-apartment/actions/runs/47416362855), [yard surface](https://github.com/solwation/lunden-3d-apartment/issues/2497).

The scoped parquet contract passed all five L1007 plates and all 40 standard Hus L floor meshes. The broad material test still reports the same 12 existing Kanel and duck vertex-colour diagnostics as the unmodified export.
