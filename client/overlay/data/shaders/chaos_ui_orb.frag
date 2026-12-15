// Cinders of Chaos: liquid health / mana orb (game_shaderfx). The widget image is the orb's round mask (its alpha
// cuts the orb); image-color tints the liquid. u_Params: x = fill 0..1, y = slosh 0..1 (raised by Lua when the value
// changes, then eased back), z = phase offset (two orbs do not move together), w = 1 for a bright foam line.
// Own math: a layered sine surface, a small value-noise field for the swirl, a fake sphere normal for the shading.
// A glass globe (owner 2026-10-28, preview option 2): the liquid is seen through a lens (it bulges toward the middle),
// its surface curves with the ball, light from the upper left, a darker rim, a fresnel rim light, a sharp window
// highlight with a small glint and a soft crescent reflection at the bottom.
uniform sampler2D u_Tex0;
uniform vec4 u_Color;
uniform vec4 u_Params;
uniform float u_Time;
varying vec2 v_TexCoord;

float cellHash(vec2 c)
{
    c = fract(c * vec2(0.2713, 0.4127) + vec2(0.11, 0.73));
    c += dot(c, c.yx + 23.17);
    return fract((c.x + 0.37) * (c.y + 0.61) * 47.3);
}

float valueNoise(vec2 p)
{
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 s = f * f * (3.0 - 2.0 * f);
    float a = cellHash(i);
    float b = cellHash(i + vec2(1.0, 0.0));
    float c = cellHash(i + vec2(0.0, 1.0));
    float d = cellHash(i + vec2(1.0, 1.0));
    return mix(mix(a, b, s.x), mix(c, d, s.x), s.y);
}

// The noise grid is turned off the screen axes (value noise on an upright grid read as square blocks in the liquid,
// owner screenshot 2026-10-21); the second layer turns further, so the two grids never line up.
float swirl(vec2 p, float t)
{
    mat2 turn = mat2(0.8, -0.6, 0.6, 0.8);
    float n = valueNoise(turn * (p * 4.0) + vec2(0.0, t * 0.35));
    n += 0.5 * valueNoise(turn * (turn * (p * 9.0)) - vec2(t * 0.22, t * 0.5) + vec2(5.2, 1.3));
    return n / 1.5;
}

// Round bubbles rising: a square grid of cells moving up, about one cell in three holds a bubble at its own place and
// size, kept inside its cell, with a soft edge and a lighter rim. (The first bubbles were the peaks of a 22 x 14 value
// noise: upright rectangles that looked like enlarged pixels.)
float bubbles(vec2 uv, float t)
{
    vec2 p = vec2(uv.x * 11.0, uv.y * 11.0 + t * 1.3);
    vec2 cell = floor(p);
    vec2 f = fract(p);
    float on = step(0.66, cellHash(cell + vec2(3.0, 5.0)));
    vec2 centre = vec2(0.3, 0.3) + 0.4 * vec2(cellHash(cell + vec2(7.0, 3.0)), cellHash(cell + vec2(1.0, 9.0)));
    float radius = 0.1 + 0.12 * cellHash(cell + vec2(4.0, 11.0));
    float d = length(f - centre);
    float body = 1.0 - smoothstep(radius - 0.1, radius, d);
    float rim = body * smoothstep(radius * 0.3, radius, d);
    return on * (0.45 * body + 0.55 * rim);
}

void main()
{
    vec4 mask = texture2D(u_Tex0, v_TexCoord);
    if (mask.a < 0.01)
        discard;
    float t = u_Time + u_Params.z * 7.0;
    vec2 c = v_TexCoord - vec2(0.5);
    float r = clamp(length(c) * 2.0, 0.0, 1.0);
    // a sphere seen from the front: the normal's z falls off to the rim
    float nz = sqrt(max(0.0, 1.0 - r * r));
    // the lens: the liquid is read nearer the middle toward the rim, so it bulges like seen through glass
    vec2 uv = vec2(0.5) + c * (1.0 - 0.3 * (1.0 - nz));

    float fill = clamp(u_Params.x, 0.0, 1.0);
    float slosh = clamp(u_Params.y, 0.0, 1.0);
    float amp = 0.012 + 0.035 * slosh;
    float wave = sin(uv.x * 9.0 + t * 2.1) * amp
               + sin(uv.x * 17.0 - t * 3.3) * amp * 0.45
               + sin(uv.x * 4.0 + t * 0.9 + 1.7) * amp * 0.8;
    // Read height in screen space. Lens distortion applies to the currents only,
    // so even the first and last few percent remain visible.
    float span = 4.0 * fill * (1.0 - fill);
    float meniscus = (0.018 - 0.13 * c.x * c.x) * span;
    float level = 1.0 - fill + meniscus + wave * span;
    float dy = v_TexCoord.y - level;
    float below = smoothstep(-0.009, 0.009, dy);
    vec3 tint = u_Color.rgb;
    float depth = clamp(dy / max(0.05, fill), 0.0, 1.0);
    float sw = swirl(uv + vec2(0.0, -t * 0.03), t);
    // Light refracted through the lower hemisphere, moving with the current.
    float focus = length((uv - vec2(0.57, 0.78)) * vec2(1.8, 3.6));
    float pool = 1.0 - smoothstep(0.0, 0.68, focus + 0.22 * (sw - 0.5));
    vec3 liquid = tint * (0.64 + 0.86 * sw) * (1.13 - 0.35 * depth);
    liquid += mix(tint, vec3(1.0), 0.24) * bubbles(uv, t) * (0.62 - 0.36 * depth);
    liquid += (tint + vec3(0.16)) * pool * (0.35 + sw);
    float foam = (1.0 - smoothstep(0.0, 0.036, abs(dy - 0.012))) * smoothstep(0.0, 0.18, span);
    liquid = mix(liquid, mix(tint, vec3(1.0), 0.57), foam * (0.35 + 0.5 * u_Params.w));
    vec3 glass = vec3(0.05, 0.045, 0.06) + tint * (0.06 + 0.05 * (1.0 - nz));
    vec3 col = mix(glass, liquid, below);
    // the ball lit from the upper left, an inner shadow at the rim
    vec2 p = v_TexCoord;
    float lit = clamp(dot(vec3(c * 2.0, nz), vec3(-0.45, -0.55, 0.7)), 0.0, 1.0);
    col *= 0.64 + 0.55 * lit;
    col *= 1.0 - 0.72 * smoothstep(0.69, 1.0, r);
    // fresnel rim light, stronger at the top
    float fres = pow(1.0 - nz, 3.0) * (0.6 + 0.4 * (1.0 - p.y));
    col += mix(tint, vec3(1.0), 0.5) * fres * 0.5;
    // the window highlight: a sharp oval at the upper left, turned like the noise grid, and a small glint under it
    vec2 d = p - vec2(0.315, 0.235);
    float spec = length(vec2(dot(d, vec2(0.82, -0.57)) / 0.143,
                             dot(d, vec2(0.57, 0.82)) / 0.064));
    col += vec3(0.23) * (1.0 - smoothstep(0.0, 2.6, spec));
    col += vec3(0.76) * (1.0 - smoothstep(0.48, 1.1, spec));
    col += vec3(1.0) * (1.0 - smoothstep(0.012, 0.03, length(p - vec2(0.25, 0.38)))) * 0.8;
    // a soft crescent reflection along the bottom of the rim
    float crescent = smoothstep(0.86, 0.92, r) * (1.0 - smoothstep(0.92, 0.98, r)) * smoothstep(0.55, 0.85, p.y)
                   * (1.0 - smoothstep(0.2, 0.45, abs(p.x - 0.5)));
    col += mix(tint, vec3(1.0), 0.6) * crescent * 0.5;
    col = clamp(col, 0.0, 1.0);
    gl_FragColor = vec4(col, mask.a * u_Color.a);
}
