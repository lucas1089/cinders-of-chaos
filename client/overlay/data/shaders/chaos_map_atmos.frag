// Cinders of Chaos: map atmosphere (O895; game_visualfx atmos_logic.lua, base patch 0237). One pass over the map picture in
// place of chaos_map_grade while the player is in a biome with an atmosphere (Options > Graphics "Atmosfera" Low or High).
// The light map multiplies the result afterwards, so the fog and the grade are lit by the lights like the ground under them.
// Reads: the map picture (u_Tex0), the fog noise chaos_fog_noise.png (u_Tex1: r and g two tileable noises, b white noise
// for the grain), the per-tile water mask (u_Tex2, r). Vertex stage chaos_map_vertex.frag.
//   fog       two noise layers in world tiles (v_Fog1, v_Fog2), density = smoothstep(lo, hi, 0.55 n1 + 0.65 n2), thicker on
//             low ground: the low-ground signal is 1 - luma of the picture, or the water mask (maskMix 1, the swamp)
//   shafts    up to five slanted soft bands over the screen (3 in the dark look), streaked by the noise, swaying
//   grade     saturation kept, greens toward olive, shadow and highlight tints, contrast and lift, vignette, exposure,
//             gamma and a black floor, film grain; the area mood of 0153 (u_Params, u_Params2) still adds its tint,
//             saturation and contrast
//   shimmer   a heat wobble of the picture by up to u_Atmos7.w texels (hell, High only)
// With every value neutral (atmos_logic.lua A.neutral) the result is the plain grade of chaos_map_grade.frag (or the picture
// itself): the two shaders swap at the end of a fade without a visible step. Uniforms (paintershaderprogram.h, 0237):
//   u_Atmos0 fog rgb, alpha | u_Atmos1 lo, hi, low-ground term, mask mix | u_Atmos2 shadow tint rgb, vignette
//   u_Atmos3 highlight tint rgb, saturation kept | u_Atmos4 olive, contrast, lift, exposure | u_Atmos5 gamma, floor, grain
//   sigma, shadow curve | u_Atmos6 shaft rgb, strength | u_Atmos7 shaft width, sway, count, shimmer | u_AtmosT shimmer
//   phase xy, grain seed zw. GLSL 1.10 / ES 1.00, no loops, no derivatives; branches only on uniforms.
uniform sampler2D u_Tex0;
uniform sampler2D u_Tex1;
uniform sampler2D u_Tex2;
varying vec2 v_TexCoord;
varying vec2 v_Norm;
varying vec2 v_Fog1;
varying vec2 v_Fog2;
varying vec2 v_Mask;
varying vec2 v_Texel;
uniform vec4 u_Params;
uniform vec4 u_Params2;
uniform vec4 u_Atmos0;
uniform vec4 u_Atmos1;
uniform vec4 u_Atmos2;
uniform vec4 u_Atmos3;
uniform vec4 u_Atmos4;
uniform vec4 u_Atmos5;
uniform vec4 u_Atmos6;
uniform vec4 u_Atmos7;
uniform vec4 u_AtmosT;

float luma(vec3 c)
{
    return dot(c, vec3(0.299, 0.587, 0.114));
}

float shaft(float u, float pos, float width, float strength)
{
    float d = (u - pos) / width;
    return strength * exp(-d * d);
}

void main()
{
    vec2 tc = v_TexCoord;
    if (u_Atmos7.w > 0.0) {
        vec2 s = texture2D(u_Tex1, v_Fog1 * 4.0 + u_AtmosT.xy).rg - 0.5;
        tc += s * 2.0 * u_Atmos7.w * v_Texel;
    }
    vec4 c = texture2D(u_Tex0, tc);
    vec3 col = c.rgb;
    float l0 = luma(col);

    // fog
    float n1 = texture2D(u_Tex1, v_Fog1).r;
    float n2 = texture2D(u_Tex1, v_Fog2).g;
    float dens = smoothstep(u_Atmos1.x, u_Atmos1.y, n1 * 0.55 + n2 * 0.65);
    float low = mix(1.0 - l0, texture2D(u_Tex2, v_Mask).r, u_Atmos1.w);
    dens = clamp(dens * (1.0 - u_Atmos1.z * 0.5 + u_Atmos1.z * low), 0.0, 1.0);
    float a = u_Atmos0.w * dens;
    vec3 fogc = u_Atmos0.rgb * (0.75 + 0.5 * dens) * 0.85 + vec3(l0 * 0.12);
    col = mix(col, fogc, a);

    // shafts: slanted 35 degrees, positions across the screen as the prototype's; three of five in the dark look
    if (u_Atmos6.w > 0.0) {
        vec2 p = v_Norm * 0.5 + 0.5;
        float u = p.x * 0.819 - p.y * 0.5625 * 0.574;
        float w = max(u_Atmos7.x, 0.01);
        float sw = u_Atmos7.y;
        float b = shaft(u, 0.10 + sw, 0.012 * w, 1.0) + shaft(u, 0.47 + sw * 2.0, 0.016 * w, 0.9)
                + shaft(u, 0.80 + sw * 3.0, 0.013 * w, 0.8);
        if (u_Atmos7.z > 3.5)
            b += shaft(u, 0.23 + sw * 1.5, 0.006 * w, 0.7) + shaft(u, 0.62 + sw * 2.5, 0.005 * w, 0.6);
        float along = texture2D(u_Tex1, vec2(u * 3.5, p.y * 0.25 + sw * 4.0)).r * 0.7 + 0.3;
        col += u_Atmos6.rgb * (b * along * (0.45 + 0.55 * dens) * u_Atmos6.w);
    }

    // grade
    col = clamp(col, 0.0, 1.0);
    float l = luma(col);
    col = mix(vec3(l), col, clamp(u_Atmos3.w + u_Params.w, 0.0, 1.0));
    if (u_Atmos4.x > 0.0) {
        float ex = clamp(col.g - max(col.r, col.b), 0.0, 1.0) * u_Atmos4.x;
        col += vec3(ex * 0.55, -ex, ex * 0.15);
    }
    float dl = 1.0 - l;
    col += u_Atmos2.rgb * dl * mix(1.0, dl, u_Atmos5.w) + u_Atmos3.rgb * l;
    col += u_Params.xyz;
    col = (col - 0.5) * (u_Atmos4.y + u_Params2.x) + 0.5 + u_Atmos4.z;
    float r = length(v_Norm * vec2(0.88, 0.95));
    col *= 1.0 - u_Atmos2.w * smoothstep(0.50, 1.28, r);
    col = pow(clamp(col * u_Atmos4.w, 0.0, 1.0), vec3(max(u_Atmos5.x, 0.1)));
    col = u_Atmos5.y + (1.0 - u_Atmos5.y) * col;
    if (u_Atmos5.z > 0.0)
        col += (texture2D(u_Tex1, gl_FragCoord.xy / 256.0 + u_AtmosT.zw).b - 0.5) * 3.464 * u_Atmos5.z;
    gl_FragColor = vec4(clamp(col, 0.0, 1.0), c.a);
}
