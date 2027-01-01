# The river's mallards from Realism Foundry 3D (#3554)

Before (Lunden's own model) and after, same camera, same time. The birds are smaller because they now have a real mallard's
size: 63 cm instead of over a metre.

| Picture | Shows |
| --- | --- |
| `computer.jpg` | On the bank and swimming, 1280 x 720, full detail. Left before, right after |
| `phone.jpg` | The same on an iPhone-sized screen in landscape, light detail |
| `behaviour.jpg` | Dabbling, head under and tail up, preening, sleeping, rushing off. Above before, below after |
| `card.jpg` | The collection cards, drake and hen, each before and after |
| `unreal-clips.jpg` | The 13 clips exported for Unreal at 45 % of their length, read back from the exported files |

| Four birds | Draws | Triangles | Pictures |
| --- | ---: | ---: | --- |
| Before | 4 | 5,248 | none |
| After, computer | 4 | 48,088 | 2 x 3 at 1024 px |
| After, phone | 4 | 9,480 | 2 x 3 at 512 px |

The models are made when somebody comes near the river, at most 3 ms of a frame at a time (about 450 frames on a computer,
200 on a phone), so the start of the game is not affected: it even loads 60 kB less.
