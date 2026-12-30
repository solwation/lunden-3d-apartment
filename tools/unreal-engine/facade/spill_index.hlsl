// Each opening occupies one unit square with a one-unit gutter to the next.
// One merged mesh, one material. The triangle's UV cell selects the web pane's clock.
uint2 cell = (uint2)floor((UV + .5) * .5);
uint poolIndex = min(cell.x + cell.y * $stride, $last);
UV -= 2.0 * cell;
static const float4 Hours[$count] = { $hours };
static const float3 Flags[$count] = { $flags };
float4 hours = Hours[poolIndex];
float3 flags = Flags[poolIndex];
float OnHour = hours.x, OffHour = hours.y, Wake = hours.z, Leave = hours.w;
float Hall = flags.x, Home = flags.y, Morning = flags.z;
float LocalPower = 1;
