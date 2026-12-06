// Cinders of Chaos: vertex stage of the map shaders chaos_map_grade and chaos_map_atmos (game_visualfx).
// The game map's picture is drawn as one quad whose corners are in screen pixels and u_Center is the middle of that quad
// (DrawQueue map shader, graphicalapplication.cpp). v_Norm: -1..1 across the quad on both axes (0, 0 in the middle), the
// frame of the vignette; v_TexCoord: the picture's own texture coordinate.
// Map atmosphere (O895, base patch 0237): a_TexCoord is in texels of the map framebuffer. v_Fog1 / v_Fog2 are the two fog
// layers' noise coordinates, anchored to the world: u_MapOrigin holds each layer's origin (the world tile under texel 0
// times the layer's scale, plus its drift; the engine takes the fraction in double precision, so the numbers stay small)
// and u_AtmosUV.xy each layer's step per texel. v_Mask is the coordinate of the per-tile water mask (u_AtmosUV.zw: one over
// the texels across the mask). v_Texel is one framebuffer texel in texture coordinates (the heat shimmer). The grade shader
// does not read these; a client without the patch leaves the uniforms at 0.
attribute vec2 a_Vertex;
attribute vec2 a_TexCoord;
uniform mat3 u_TransformMatrix;
uniform mat3 u_ProjectionMatrix;
uniform mat3 u_TextureMatrix;
uniform vec2 u_Center;
uniform vec4 u_MapOrigin;
uniform vec4 u_AtmosUV;
varying vec2 v_TexCoord;
varying vec2 v_Norm;
varying vec2 v_Fog1;
varying vec2 v_Fog2;
varying vec2 v_Mask;
varying vec2 v_Texel;

void main()
{
    gl_Position = vec4((u_ProjectionMatrix * u_TransformMatrix * vec3(a_Vertex.xy, 1.0)).xy, 1.0, 1.0);
    v_TexCoord = (u_TextureMatrix * vec3(a_TexCoord, 1.0)).xy;
    vec2 d = a_Vertex - u_Center;
    v_Norm = d / max(abs(d), vec2(1.0));
    v_Fog1 = u_MapOrigin.xy + a_TexCoord * u_AtmosUV.x;
    v_Fog2 = u_MapOrigin.zw + a_TexCoord * u_AtmosUV.y;
    v_Mask = a_TexCoord * u_AtmosUV.zw;
    v_Texel = (u_TextureMatrix * vec3(1.0, 1.0, 0.0)).xy;
}
