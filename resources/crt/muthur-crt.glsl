// MU/TH/UR CRT shader for Ghostty (custom-shader, Shadertoy-style entry point).
// Barrel curvature, scanlines, green phosphor tint, soft glow, vignette, slight flicker.
// Ghostty provides: iChannel0 (terminal image), iResolution, iTime.

const float CURVATURE   = 0.10;  // 0 = flat glass
const float SCANLINE    = 0.30;  // scanline darkness, 0..1
const float GLOW        = 0.55;  // phosphor bloom strength
const float VIGNETTE    = 0.35;
const float FLICKER     = 0.015;
const vec3  PHOSPHOR    = vec3(0.30, 1.00, 0.45);

vec2 curve(vec2 uv) {
    uv = uv * 2.0 - 1.0;
    vec2 offset = abs(uv.yx) * CURVATURE;
    uv += uv * offset * offset;
    return uv * 0.5 + 0.5;
}

vec3 sampleTerm(vec2 uv) {
    return texture(iChannel0, uv).rgb;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = curve(fragCoord / iResolution.xy);

    // Outside the curved glass: black bezel
    if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    vec3 col = sampleTerm(uv);

    // Cheap bloom: average a small cross of neighbours
    vec2 px = 1.5 / iResolution.xy;
    vec3 blur = sampleTerm(uv + vec2(px.x, 0.0)) + sampleTerm(uv - vec2(px.x, 0.0))
              + sampleTerm(uv + vec2(0.0, px.y)) + sampleTerm(uv - vec2(0.0, px.y));
    col += blur * 0.25 * GLOW;

    // Monochrome green phosphor
    float lum = dot(col, vec3(0.299, 0.587, 0.114));
    col = PHOSPHOR * lum;

    // Scanlines (one dark band every two physical pixels)
    float scan = 0.5 + 0.5 * sin(fragCoord.y * 3.14159);
    col *= 1.0 - SCANLINE * scan;

    // Vignette
    vec2 v = uv * (1.0 - uv.yx);
    col *= pow(v.x * v.y * 16.0, VIGNETTE);

    // Flicker
    col *= 1.0 - FLICKER * (0.5 + 0.5 * sin(iTime * 60.0));

    fragColor = vec4(col, 1.0);
}
