#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <math.h>
#include <string.h>

typedef struct { float x, y, z; } V3;
typedef struct { float u, v; } V2;

static inline V3 v3_add(V3 a, V3 b){ return (V3){a.x+b.x, a.y+b.y, a.z+b.z}; }
static inline V3 v3_sub(V3 a, V3 b){ return (V3){a.x-b.x, a.y-b.y, a.z-b.z}; }
static inline V3 v3_cross(V3 a, V3 b){ return (V3){a.y*b.z-a.z*b.y, a.z*b.x-a.x*b.z, a.x*b.y-a.y*b.x}; }
static inline float v3_dot(V3 a, V3 b){ return a.x*b.x + a.y*b.y + a.z*b.z; }
static inline V3 v3_norm(V3 a){
    float l = sqrtf(v3_dot(a, a));
    if (l < 1e-8f) return (V3){0,1,0};
    return (V3){a.x/l, a.y/l, a.z/l};
}

typedef struct {
    int32_t w, h;
    uint8_t *rgba;
} Tex;

static Tex textures[64];
static int num_tex = 0;

static V3 *rest_pos = NULL;
static V3 *rest_nrm = NULL;
static V2 *uvs = NULL;
static uint16_t *jids = NULL;
static float *jwts = NULL;
static int num_verts = 0;

static int32_t *tri_idx = NULL;
static uint8_t *tri_tex = NULL;
static int num_tris = 0;

static float *zbuf = NULL;
static uint8_t *frame = NULL;
static int W = 320, H = 320;

static void clear_frame(uint8_t r, uint8_t g, uint8_t b) {
    for (int y = 0; y < H; y++) {
        float t = (float)y / (float)H;
        uint8_t br = (uint8_t)(r * (1.0f - 0.28f*t));
        uint8_t bg = (uint8_t)(g * (1.0f - 0.25f*t));
        uint8_t bb = (uint8_t)(b * (1.0f - 0.20f*t));
        for (int x = 0; x < W; x++) {
            int idx = (y*W + x);
            zbuf[idx] = 1e9f;
            frame[idx*3+0] = br;
            frame[idx*3+1] = bg;
            frame[idx*3+2] = bb;
        }
    }
}

static inline void sample_tex(int tid, float u, float v, uint8_t *r, uint8_t *g, uint8_t *b) {
    if (tid < 0 || tid >= num_tex) { *r=200; *g=200; *b=200; return; }
    Tex *tx = &textures[tid];
    u = u - floorf(u);
    v = v - floorf(v);
    int px = (int)(u * (tx->w - 1));
    int py = (int)(v * (tx->h - 1));
    if (px < 0) px = 0; if (px >= tx->w) px = tx->w - 1;
    if (py < 0) py = 0; if (py >= tx->h) py = tx->h - 1;
    uint8_t *p = &tx->rgba[(py * tx->w + px) * 4];
    *r = p[0]; *g = p[1]; *b = p[2];
}

static void draw_ground_plane(V3 cam, V3 target, float fov_y) {
    V3 fwd = v3_norm(v3_sub(target, cam));
    V3 right = v3_norm(v3_cross(fwd, (V3){0,1,0}));
    V3 up = v3_cross(right, fwd);
    float aspect = (float)W / (float)H;
    float th = tanf(fov_y * 0.5f);
    for (int y = H/2; y < H; y++) {
        float ndcy = 1.0f - 2.0f * ((float)y + 0.5f) / (float)H;
        for (int x = 0; x < W; x++) {
            float ndcx = 2.0f * ((float)x + 0.5f) / (float)W - 1.0f;
            V3 rd = v3_norm((V3){
                fwd.x + right.x * ndcx * th * aspect + up.x * ndcy * th,
                fwd.y + right.y * ndcx * th * aspect + up.y * ndcy * th,
                fwd.z + right.z * ndcx * th * aspect + up.z * ndcy * th,
            });
            if (rd.y < -0.002f) {
                float t = -cam.y / rd.y;
                if (t > 0.0f && t < 18.0f) {
                    float gx = cam.x + rd.x * t;
                    float gz = cam.z + rd.z * t;
                    int cx = (int)floorf(gx * 4.0f);
                    int cz = (int)floorf(gz * 4.0f);
                    int chk = ((cx + cz) & 1);
                    float fade = 1.0f - fminf(1.0f, t / 12.0f);
                    uint8_t base = chk ? 46 : 36;
                    float line = (fabsf(gx - roundf(gx*4.0f)/4.0f) < 0.012f || fabsf(gz - roundf(gz*4.0f)/4.0f) < 0.012f) ? 14.0f : 0.0f;
                    int idx = (y * W + x) * 3;
                    frame[idx+0] = (uint8_t)(frame[idx+0]*(1-fade) + (base+line)*fade);
                    frame[idx+1] = (uint8_t)(frame[idx+1]*(1-fade) + (base+6+line)*fade);
                    frame[idx+2] = (uint8_t)(frame[idx+2]*(1-fade) + (base+14+line)*fade);
                    zbuf[y * W + x] = v3_dot(v3_sub((V3){gx,0,gz}, cam), fwd);
                }
            }
        }
    }
}

static void render_pose(const float *skin_mats, V3 cam, V3 target, float fov_y, uint8_t *out_rgb) {
    clear_frame(28, 36, 48);
    draw_ground_plane(cam, target, fov_y);

    V3 *sk_pos = (V3*)malloc(sizeof(V3) * num_verts);
    V3 *sk_nrm = (V3*)malloc(sizeof(V3) * num_verts);

    for (int i = 0; i < num_verts; i++) {
        V3 p = rest_pos[i], n = rest_nrm[i];
        V3 op = {0,0,0}, on = {0,0,0};
        for (int k = 0; k < 4; k++) {
            float wt = jwts[i*4 + k];
            if (wt <= 1e-6f) continue;
            const float *m = &skin_mats[jids[i*4 + k] * 16]; // row-major 4x4
            op.x += wt * (m[0]*p.x + m[1]*p.y + m[2]*p.z + m[3]);
            op.y += wt * (m[4]*p.x + m[5]*p.y + m[6]*p.z + m[7]);
            op.z += wt * (m[8]*p.x + m[9]*p.y + m[10]*p.z + m[11]);
            on.x += wt * (m[0]*n.x + m[1]*n.y + m[2]*n.z);
            on.y += wt * (m[4]*n.x + m[5]*n.y + m[6]*n.z);
            on.z += wt * (m[8]*n.x + m[9]*n.y + m[10]*n.z);
        }
        sk_pos[i] = op;
        sk_nrm[i] = v3_norm(on);
    }

    V3 fwd = v3_norm(v3_sub(target, cam));
    V3 right = v3_norm(v3_cross(fwd, (V3){0,1,0}));
    V3 up = v3_cross(right, fwd);
    float aspect = (float)W / (float)H;
    float f = 1.0f / tanf(fov_y * 0.5f);
    V3 ldir = v3_norm((V3){0.45f, 0.85f, 0.55f});

    for (int ti = 0; ti < num_tris; ti++) {
        int i0 = tri_idx[ti*3+0], i1 = tri_idx[ti*3+1], i2 = tri_idx[ti*3+2];
        V3 p0 = sk_pos[i0], p1 = sk_pos[i1], p2 = sk_pos[i2];
        V3 d0 = v3_sub(p0, cam), d1 = v3_sub(p1, cam), d2 = v3_sub(p2, cam);
        float z0 = v3_dot(d0, fwd), z1 = v3_dot(d1, fwd), z2 = v3_dot(d2, fwd);
        if (z0 < 0.08f || z1 < 0.08f || z2 < 0.08f) continue;

        float sx0 = (0.5f + 0.5f * (v3_dot(d0, right) * f / (aspect * z0))) * W;
        float sy0 = (0.5f - 0.5f * (v3_dot(d0, up) * f / z0)) * H;
        float sx1 = (0.5f + 0.5f * (v3_dot(d1, right) * f / (aspect * z1))) * W;
        float sy1 = (0.5f - 0.5f * (v3_dot(d1, up) * f / z1)) * H;
        float sx2 = (0.5f + 0.5f * (v3_dot(d2, right) * f / (aspect * z2))) * W;
        float sy2 = (0.5f - 0.5f * (v3_dot(d2, up) * f / z2)) * H;

        float area = (sx1 - sx0)*(sy2 - sy0) - (sx2 - sx0)*(sy1 - sy0);
        if (fabsf(area) < 0.05f) continue;

        int minx = (int)floorf(fminf(sx0, fminf(sx1, sx2))); if (minx < 0) minx = 0;
        int maxx = (int)ceilf(fmaxf(sx0, fmaxf(sx1, sx2))); if (maxx >= W) maxx = W - 1;
        int miny = (int)floorf(fminf(sy0, fminf(sy1, sy2))); if (miny < 0) miny = 0;
        int maxy = (int)ceilf(fmaxf(sy0, fmaxf(sy1, sy2))); if (maxy >= H) maxy = H - 1;

        float inv_a = 1.0f / area;
        int tid = tri_tex[ti];
        V2 uv0 = uvs[i0], uv1 = uvs[i1], uv2 = uvs[i2];
        V3 n0 = sk_nrm[i0], n1 = sk_nrm[i1], n2 = sk_nrm[i2];

        for (int py = miny; py <= maxy; py++) {
            float cy = py + 0.5f;
            for (int px = minx; px <= maxx; px++) {
                float cx = px + 0.5f;
                float w0 = ((sx1 - cx)*(sy2 - cy) - (sx2 - cx)*(sy1 - cy)) * inv_a;
                float w1 = ((sx2 - cx)*(sy0 - cy) - (sx0 - cx)*(sy2 - cy)) * inv_a;
                float w2 = 1.0f - w0 - w1;
                if (w0 < -0.001f || w1 < -0.001f || w2 < -0.001f) continue;

                float iz = w0/z0 + w1/z1 + w2/z2;
                float z = 1.0f / iz;
                int pidx = py * W + px;
                if (z < zbuf[pidx]) {
                    zbuf[pidx] = z;
                    float u = (w0*uv0.u/z0 + w1*uv1.u/z1 + w2*uv2.u/z2) * z;
                    float v = (w0*uv0.v/z0 + w1*uv1.v/z1 + w2*uv2.v/z2) * z;
                    uint8_t tr, tg, tb;
                    sample_tex(tid, u, v, &tr, &tg, &tb);
                    V3 nm = v3_norm((V3){
                        w0*n0.x + w1*n1.x + w2*n2.x,
                        w0*n0.y + w1*n1.y + w2*n2.y,
                        w0*n0.z + w1*n1.z + w2*n2.z,
                    });
                    float diff = fmaxf(0.0f, v3_dot(nm, ldir));
                    float lit = 0.42f + 0.65f * diff;
                    frame[pidx*3+0] = (uint8_t)fminf(255.0f, tr * lit);
                    frame[pidx*3+1] = (uint8_t)fminf(255.0f, tg * lit);
                    frame[pidx*3+2] = (uint8_t)fminf(255.0f, tb * lit);
                }
            }
        }
    }
    memcpy(out_rgb, frame, (size_t)W * H * 3);
    free(sk_pos);
    free(sk_nrm);
}

int main(int argc, char **argv) {
    if (argc < 3) return 1;
    FILE *fi = fopen(argv[1], "rb");
    if (!fi) return 2;

    fread(&W, 4, 1, fi);
    fread(&H, 4, 1, fi);
    zbuf = (float*)malloc(sizeof(float) * W * H);
    frame = (uint8_t*)malloc(3 * W * H);

    fread(&num_tex, 4, 1, fi);
    for (int i = 0; i < num_tex; i++) {
        fread(&textures[i].w, 4, 1, fi);
        fread(&textures[i].h, 4, 1, fi);
        size_t sz = (size_t)textures[i].w * textures[i].h * 4;
        textures[i].rgba = (uint8_t*)malloc(sz);
        fread(textures[i].rgba, 1, sz, fi);
    }

    fread(&num_verts, 4, 1, fi);
    rest_pos = (V3*)malloc(sizeof(V3) * num_verts);
    rest_nrm = (V3*)malloc(sizeof(V3) * num_verts);
    uvs = (V2*)malloc(sizeof(V2) * num_verts);
    jids = (uint16_t*)malloc(sizeof(uint16_t) * 4 * num_verts);
    jwts = (float*)malloc(sizeof(float) * 4 * num_verts);
    fread(rest_pos, sizeof(V3), num_verts, fi);
    fread(rest_nrm, sizeof(V3), num_verts, fi);
    fread(uvs, sizeof(V2), num_verts, fi);
    fread(jids, sizeof(uint16_t), 4 * num_verts, fi);
    fread(jwts, sizeof(float), 4 * num_verts, fi);

    fread(&num_tris, 4, 1, fi);
    tri_idx = (int32_t*)malloc(sizeof(int32_t) * 3 * num_tris);
    tri_tex = (uint8_t*)malloc(num_tris);
    fread(tri_idx, sizeof(int32_t), 3 * num_tris, fi);
    fread(tri_tex, 1, num_tris, fi);

    int num_poses = 0;
    fread(&num_poses, 4, 1, fi);
    int num_joints = 0;
    fread(&num_joints, 4, 1, fi);

    FILE *fo = fopen(argv[2], "wb");
    uint8_t *out_rgb = (uint8_t*)malloc(3 * W * H);
    float *mats = (float*)malloc(sizeof(float) * 16 * num_joints);
    for (int p = 0; p < num_poses; p++) {
        V3 cam, tgt;
        float fov;
        fread(&cam, sizeof(V3), 1, fi);
        fread(&tgt, sizeof(V3), 1, fi);
        fread(&fov, sizeof(float), 1, fi);
        fread(mats, sizeof(float), 16 * num_joints, fi);
        render_pose(mats, cam, tgt, fov, out_rgb);
        fwrite(out_rgb, 1, (size_t)W * H * 3, fo);
    }
    fclose(fi);
    fclose(fo);
    return 0;
}
