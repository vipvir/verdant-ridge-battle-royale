#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <math.h>

#define H_RES 1025
#define C_RES 257
#define T_RES 2048
#define S_RES 1024
#define WORLD_SIZE 2048.0
#define HALF_WORLD 1024.0
#define MIN_H -18.0
#define MAX_H 120.0

static inline double clampd(double x, double a, double b) {
    return x < a ? a : (x > b ? b : x);
}

static inline double lerpd(double a, double b, double t) {
    return a + (b - a) * t;
}

static inline double smoothstep(double a, double b, double x) {
    double t = clampd((x - a) / (b - a), 0.0, 1.0);
    return t * t * (3.0 - 2.0 * t);
}

static inline double smootherstep(double a, double b, double x) {
    double t = clampd((x - a) / (b - a), 0.0, 1.0);
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0);
}

static uint32_t hash2i(int ix, int iz, uint32_t seed) {
    uint32_t h = (uint32_t)ix * 374761393u + (uint32_t)iz * 668265263u + seed * 1442695041u;
    h = (h ^ (h >> 13)) * 1274126177u;
    return h ^ (h >> 16);
}

static double hash2d(int ix, int iz, uint32_t seed) {
    return (double)(hash2i(ix, iz, seed) & 0x00FFFFFFu) / (double)0x00FFFFFFu;
}

static double vnoise(double x, double z, uint32_t seed) {
    int ix = (int)floor(x);
    int iz = (int)floor(z);
    double fx = x - ix;
    double fz = z - iz;
    double ux = fx * fx * (3.0 - 2.0 * fx);
    double uz = fz * fz * (3.0 - 2.0 * fz);
    double a = hash2d(ix, iz, seed);
    double b = hash2d(ix + 1, iz, seed);
    double c = hash2d(ix, iz + 1, seed);
    double d = hash2d(ix + 1, iz + 1, seed);
    return lerpd(lerpd(a, b, ux), lerpd(c, d, ux), uz);
}

static double fbm(double x, double z, int octaves, uint32_t seed) {
    double sum = 0.0;
    double amp = 0.5;
    double freq = 1.0;
    double norm = 0.0;
    for (int i = 0; i < octaves; i++) {
        sum += amp * vnoise(x * freq, z * freq, seed + (uint32_t)(i * 97));
        norm += amp;
        amp *= 0.5;
        freq *= 2.03;
    }
    return sum / norm;
}

static double ridged_fbm(double x, double z, int octaves, uint32_t seed) {
    double sum = 0.0;
    double amp = 0.5;
    double freq = 1.0;
    double norm = 0.0;
    for (int i = 0; i < octaves; i++) {
        double n = vnoise(x * freq, z * freq, seed + (uint32_t)(i * 131));
        double r = 1.0 - fabs(n * 2.0 - 1.0);
        r = r * r;
        sum += amp * r;
        norm += amp;
        amp *= 0.5;
        freq *= 2.07;
    }
    return sum / norm;
}

static double dist_seg(double px, double pz, double ax, double az, double bx, double bz, double *out_t) {
    double dx = bx - ax;
    double dz = bz - az;
    double len2 = dx * dx + dz * dz;
    if (len2 < 1e-9) {
        if (out_t) *out_t = 0.0;
        return hypot(px - ax, pz - az);
    }
    double t = clampd(((px - ax) * dx + (pz - az) * dz) / len2, 0.0, 1.0);
    if (out_t) *out_t = t;
    double qx = ax + t * dx;
    double qz = az + t * dz;
    return hypot(px - qx, pz - qz);
}

static const double RIVER_PTS[][2] = {
    {-350.0, -350.0},
    {-275.0, -245.0},
    {-195.0, -210.0},
    {-115.0, -105.0},
    { -35.0,  -15.0},
    {  35.0,   75.0},
    { 130.0,  155.0},
    { 215.0,  260.0},
    { 305.0,  310.0},
    { 395.0,  395.0}
};
#define NUM_RIVER_PTS 10

typedef struct {
    double ax, az, bx, bz;
    int is_bridge;
} RoadSeg;

#define MAX_SMOOTH_ROADS 512
static RoadSeg g_roads[MAX_SMOOTH_ROADS];
static int g_num_roads = 0;

static void add_smooth_chain(const double pts[][2], int n) {
    double cur[128][2];
    double nxt[128][2];
    if (n < 2) return;
    for (int i = 0; i < n; i++) {
        cur[i][0] = pts[i][0];
        cur[i][1] = pts[i][1];
    }
    int count = n;
    for (int iter = 0; iter < 2; iter++) {
        int out = 0;
        nxt[out][0] = cur[0][0];
        nxt[out][1] = cur[0][1];
        out++;
        for (int i = 0; i < count - 1; i++) {
            double p0x = cur[i][0], p0z = cur[i][1];
            double p1x = cur[i + 1][0], p1z = cur[i + 1][1];
            if (i > 0) {
                nxt[out][0] = 0.75 * p0x + 0.25 * p1x;
                nxt[out][1] = 0.75 * p0z + 0.25 * p1z;
                out++;
            }
            if (i < count - 2) {
                nxt[out][0] = 0.25 * p0x + 0.75 * p1x;
                nxt[out][1] = 0.25 * p0z + 0.75 * p1z;
                out++;
            }
        }
        nxt[out][0] = cur[count - 1][0];
        nxt[out][1] = cur[count - 1][1];
        out++;
        memcpy(cur, nxt, (size_t)out * sizeof(cur[0]));
        count = out;
    }
    for (int i = 0; i < count - 1 && g_num_roads < MAX_SMOOTH_ROADS; i++) {
        g_roads[g_num_roads++] = (RoadSeg){cur[i][0], cur[i][1], cur[i + 1][0], cur[i + 1][1], 0};
    }
}

static void add_bridge_seg(double ax, double az, double bx, double bz) {
    if (g_num_roads < MAX_SMOOTH_ROADS) {
        g_roads[g_num_roads++] = (RoadSeg){ax, az, bx, bz, 1};
    }
}

static void init_roads(void) {
    g_num_roads = 0;
    const double nw_loop[][2] = {
        {-350, -350}, {-290, -430}, {-175, -515}, {40, -565}, {250, -525}, {420, -440}
    };
    add_smooth_chain(nw_loop, 6);

    const double east_loop[][2] = {
        {420, -440}, {545, -260}, {575, -90}, {520, 40}, {410, 175}, {270, 255}
    };
    add_smooth_chain(east_loop, 6);

    add_bridge_seg(270, 255, 185, 285);

    /* South loop passes cleanly along Verdant Hollow north avenue (40, 255) instead of slicing through houses */
    const double south_loop[][2] = {
        {185, 285}, {120, 260}, {40, 255}, {-50, 275}, {-95, 420}, {-160, 560}, {-310, 505}, {-405, 430}
    };
    add_smooth_chain(south_loop, 8);

    add_bridge_seg(-405, 430, -495, 535);
    const double port_spur[][2] = {{-495, 535}, {-545, 595}, {-580, 640}};
    add_smooth_chain(port_spur, 3);

    /* West loop passes Training Yard cleanly along its outer East/South entrance road (-205, 185) */
    const double west_loop[][2] = {
        {-340, 470}, {-405, 315}, {-320, 225}, {-205, 185}, {-365, 55}, {-575, 10}, {-640, -60}, {-615, -230}, {-475, -315}, {-350, -350}
    };
    add_smooth_chain(west_loop, 10);

    const double cross_w[][2] = {{-205, 185}, {-140, 105}, {-65, 35}};
    add_smooth_chain(cross_w, 3);
    add_bridge_seg(-65, 35, 45, -25);
    const double cross_e1[][2] = {{45, -25}, {105, -110}, {160, -220}};
    add_smooth_chain(cross_e1, 3);
    const double cross_e2[][2] = {{45, -25}, {195, 75}, {380, 200}};
    add_smooth_chain(cross_e2, 3);

    const double sum_n[][2] = {{40, -565}, {110, -410}, {160, -220}};
    add_smooth_chain(sum_n, 3);
    const double sum_s[][2] = {{45, -25}, {40, 120}, {40, 255}};
    add_smooth_chain(sum_s, 3);

    const double gorge_w[][2] = {{-350, -350}, {-335, -260}, {-305, -195}};
    add_smooth_chain(gorge_w, 3);
    add_bridge_seg(-305, -195, -165, -265);
    const double gorge_e[][2] = {{-165, -265}, {-85, -395}, {40, -565}};
    add_smooth_chain(gorge_e, 3);

    const double beacon_w[][2] = {{420, -440}, {505, -425}, {570, -430}};
    add_smooth_chain(beacon_w, 3);
    add_bridge_seg(570, -430, 665, -505);
    const double beacon_e[][2] = {{665, -505}, {705, -535}, {740, -560}};
    add_smooth_chain(beacon_e, 3);
}

typedef struct {
    double cx, cz, rad, margin, elev;
} POIPlateau;

/* Perfectly flat inner pads so every FF/PUBG building sits 100% flush with zero floating */
static const POIPlateau POIS[] = {
    { 160.0, -220.0,  70.0, 110.0, 62.0}, /* 1. Summit Citadel */
    { 420.0, -440.0, 105.0, 100.0, 21.0}, /* 2. Skyline Airfield */
    {-350.0, -350.0,  48.0,  70.0, 18.0}, /* 3. Hydro Dam apron */
    {-260.0,  120.0,  82.0,  95.0, 18.0}, /* 4. Training Yard / Timber Mill */
    {  40.0,  320.0, 118.0, 105.0, 20.0}, /* 5. Verdant Hollow (Main Town) */
    {-580.0,  640.0,  95.0, 100.0,  9.5}, /* 6. Port Coral Island */
    {-160.0,  560.0,  78.0,  95.0, 16.0}, /* 7. Ironworks Refinery */
    { 520.0,   40.0,  82.0, 105.0, 30.0}, /* 8. Terrace Farms */
    {-640.0,  -60.0,  66.0, 100.0, 48.0}, /* 9. Cliffside Ruins */
    { 740.0, -560.0,  58.0,  80.0, 22.0}  /* 10. Beacon Crag */
};
#define NUM_POIS (sizeof(POIS) / sizeof(POIS[0]))

static double river_dist(double x, double z, double *out_u) {
    double jx = (fbm(x * 0.005 + 1.2, z * 0.005 - 2.3, 3, 401) - 0.5) * 32.0;
    double jz = (fbm(x * 0.005 - 3.1, z * 0.005 + 1.8, 3, 409) - 0.5) * 32.0;
    double px = x + jx;
    double pz = z + jz;

    double best = 1e9;
    double best_u = 0.0;
    for (int i = 0; i < NUM_RIVER_PTS - 1; i++) {
        double t = 0.0;
        double d = dist_seg(px, pz, RIVER_PTS[i][0], RIVER_PTS[i][1], RIVER_PTS[i+1][0], RIVER_PTS[i+1][1], &t);
        if (d < best) {
            best = d;
            best_u = ((double)i + t) / (double)(NUM_RIVER_PTS - 1);
        }
    }
    if (out_u) *out_u = best_u;
    return best;
}

static double road_dist(double x, double z, int include_bridges, int *out_is_bridge) {
    double best = 1e9;
    int bflag = 0;
    for (int i = 0; i < g_num_roads; i++) {
        if (!include_bridges && g_roads[i].is_bridge) continue;
        double d = dist_seg(x, z, g_roads[i].ax, g_roads[i].az, g_roads[i].bx, g_roads[i].bz, NULL);
        if (d < best) {
            best = d;
            bflag = g_roads[i].is_bridge;
        }
    }
    if (out_is_bridge) *out_is_bridge = bflag;
    return best;
}

static double eval_base_terrain(double x, double z) {
    double wx = (fbm(x * 0.0021 + 3.1, z * 0.0021 - 1.7, 5, 11) - 0.5) * 340.0
              + (fbm(x * 0.0085, z * 0.0085, 3, 17) - 0.5) * 65.0;
    double wz = (fbm(x * 0.0021 - 5.4, z * 0.0021 + 2.9, 5, 23) - 0.5) * 340.0
              + (fbm(x * 0.0085 + 7.2, z * 0.0085 - 4.1, 3, 29) - 0.5) * 65.0;
    double px = x + wx;
    double pz = z + wz;

    double dx_m = (px + 30.0) / 770.0;
    double dz_m = (pz + 40.0) / 740.0;
    double r_main = hypot(dx_m, dz_m);
    double main_mask = 1.0 - smoothstep(0.70, 1.08, r_main);

    double bay_d = hypot((px - 430.0) / 300.0, (pz - 440.0) / 260.0);
    main_mask = clampd(main_mask - (1.0 - smoothstep(0.45, 1.02, bay_d)) * 0.98, 0.0, 1.0);

    double cove_nw = hypot((px + 720.0) / 220.0, (pz + 510.0) / 195.0);
    main_mask = clampd(main_mask - (1.0 - smoothstep(0.35, 0.95, cove_nw)) * 0.85, 0.0, 1.0);

    double cove_ne = hypot((px - 690.0) / 190.0, (pz + 260.0) / 180.0);
    main_mask = clampd(main_mask - (1.0 - smoothstep(0.30, 0.90, cove_ne)) * 0.65, 0.0, 1.0);

    double pwx = x + wx * 0.45 + 580.0;
    double pwz = z + wz * 0.45 - 640.0;
    double port_mask = 1.0 - smoothstep(0.65, 1.05, hypot(pwx / 235.0, pwz / 195.0));

    double bwx = x + wx * 0.35 - 740.0;
    double bwz = z + wz * 0.35 + 560.0;
    double beacon_mask = 1.0 - smoothstep(0.60, 1.04, hypot(bwx / 155.0, bwz / 135.0));

    double sb_x = x + (fbm(x * 0.008, z * 0.008, 3, 503) - 0.5) * 70.0;
    double sb_d = dist_seg(sb_x, z, -650.0, 290.0, -720.0, 480.0, NULL);
    double sandbar = (1.0 - smoothstep(14.0, 46.0, sb_d)) * 0.32;

    double land = fmax(main_mask, fmax(port_mask, fmax(beacon_mask, sandbar)));

    double shoal_n = fbm(x * 0.006 + 4.4, z * 0.006 - 2.1, 4, 37);
    double sea_floor = -16.5 + fbm(x * 0.004, z * 0.004, 3, 41) * 5.0;
    double coastal_reef = smoothstep(0.01, 0.24, land + (shoal_n - 0.5) * 0.14);
    double shelf = lerpd(sea_floor, -1.8, coastal_reef);
    shelf = lerpd(shelf, 5.5, smoothstep(0.18, 0.46, land));

    double ridge = ridged_fbm(x * 0.0023 + 1.3, z * 0.0023 + 4.7, 5, 59);
    double rolling = fbm(x * 0.0033 - 2.1, z * 0.0033 + 0.8, 5, 73);
    double detail = (fbm(x * 0.016, z * 0.016, 3, 89) - 0.5) * 4.5;

    double hills = shelf + smoothstep(0.14, 0.65, land) * (rolling * 25.0 + ridge * 36.0 + detail);

    double nw1 = exp(-((x + 610.0)*(x + 610.0) + (z + 450.0)*(z + 450.0)) / (2.0 * 155.0 * 155.0));
    double nw2 = exp(-((x + 305.0)*(x + 305.0) + (z + 635.0)*(z + 635.0)) / (2.0 * 145.0 * 145.0));
    hills += (nw1 * 60.0 + nw2 * 54.0) * (0.55 + 0.45 * ridge) * land;

    double sum_d = hypot((x - 160.0) / 220.0, (z + 220.0) / 190.0);
    hills += exp(-sum_d * sum_d * 1.35) * 42.0 * land;

    double wcliff = exp(-((x + 635.0)*(x + 635.0) + (z + 60.0)*(z + 60.0)) / (2.0 * 165.0 * 165.0));
    hills += wcliff * 35.0 * land;

    double ehill = exp(-((x - 515.0)*(x - 515.0) + (z - 40.0)*(z - 40.0)) / (2.0 * 195.0 * 195.0));
    hills += ehill * 20.0 * land;

    double rwx = x + (fbm(x * 0.012, z * 0.012, 3, 601) - 0.5) * 75.0;
    double rwz = z + (fbm(x * 0.012 + 9.0, z * 0.012 - 5.0, 3, 607) - 0.5) * 75.0;
    double res_d = hypot((rwx + 485.0) / 135.0, (rwz + 475.0) / 115.0);
    double res_mask = 1.0 - smoothstep(0.62, 1.12, res_d);
    double dam_keep = exp(-((x + 350.0)*(x + 350.0) + (z + 350.0)*(z + 350.0)) / (2.0 * 52.0 * 52.0));
    res_mask *= (1.0 - dam_keep * 0.88);
    hills = lerpd(hills, 6.2, res_mask);

    double ru = 0.0;
    double rd = river_dist(x, z, &ru);
    double river_half = lerpd(20.0, 38.0, ru * ru);
    double river_bank = river_half + 24.0;
    if (rd < river_bank) {
        double carve = 1.0 - smoothstep(river_half * 0.50, river_bank, rd);
        double bed_h = lerpd(-2.2, -4.4, ru);
        hills = lerpd(hills, bed_h, carve);
    }

    /* Completely flat inner POI pads so buildings never float */
    for (size_t i = 0; i < NUM_POIS; i++) {
        double d = hypot(x - POIS[i].cx, z - POIS[i].cz);
        if (d < POIS[i].rad + POIS[i].margin) {
            double w = 1.0 - smootherstep(POIS[i].rad, POIS[i].rad + POIS[i].margin, d);
            hills = lerpd(hills, POIS[i].elev, w);
        }
    }

    /* Runway strip at Skyline Airfield (+420, -440) */
    {
        double rx = (x - 420.0) * 0.819 + (z + 440.0) * 0.573;
        double rz = -(x - 420.0) * 0.573 + (z + 440.0) * 0.819;
        double ax = fabs(rx) - 125.0;
        double az = fabs(rz) - 24.0;
        double sd = hypot(fmax(ax, 0.0), fmax(az, 0.0));
        if (sd < 35.0) {
            double rw = 1.0 - smoothstep(0.0, 35.0, sd);
            hills = lerpd(hills, 21.0, rw);
        }
    }

    /* Level bridgehead approach pads behind abutments & carve clear channels under all 5 bridges */
    for (int i = 0; i < g_num_roads; i++) {
        if (!g_roads[i].is_bridge) continue;
        double dx = g_roads[i].bx - g_roads[i].ax;
        double dz = g_roads[i].bz - g_roads[i].az;
        double blen = hypot(dx, dz);
        if (blen < 1.0) continue;
        double ux = dx / blen, uz = dz / blen;

        /* Level road approach aprons extending 12m behind bridgeheads (without protruding into span) */
        double ap_ax = g_roads[i].ax - ux * 10.0, ap_az = g_roads[i].az - uz * 10.0;
        double da = hypot(x - ap_ax, z - ap_az);
        if (da < 24.0) {
            double wa = 1.0 - smoothstep(10.0, 24.0, da);
            double target_a = clampd(hills, 6.0, 19.5);
            hills = lerpd(hills, target_a, wa);
        }
        double ap_bx = g_roads[i].bx + ux * 10.0, ap_bz = g_roads[i].bz + uz * 10.0;
        double db = hypot(x - ap_bx, z - ap_bz);
        if (db < 24.0) {
            double wb = 1.0 - smoothstep(10.0, 24.0, db);
            double target_b = clampd(hills, 6.0, 19.5);
            hills = lerpd(hills, target_b, wb);
        }

        double bt = 0.0;
        double bd = dist_seg(x, z, g_roads[i].ax, g_roads[i].az, g_roads[i].bx, g_roads[i].bz, &bt);
        if (bd < 22.0 && bt > 0.02 && bt < 0.98) {
            double mid_w = smoothstep(0.02, 0.09, bt) * (1.0 - smoothstep(0.91, 0.98, bt));
            double lat_w = 1.0 - smoothstep(9.0, 22.0, bd);
            double w_carve = mid_w * lat_w;
            if (hills > -2.8) {
                hills = lerpd(hills, -3.2, w_carve);
            }
        }
    }

    /* Hydro Dam apron: keep drivable crest road cleanly at 18.0m */
    {
        double dwall = dist_seg(x, z, -405.0, -295.0, -295.0, -405.0, NULL);
        if (dwall < 26.0) {
            double dw = 1.0 - smoothstep(10.0, 26.0, dwall);
            hills = lerpd(hills, 18.0, dw);
        }
    }

    return clampd(hills, MIN_H, MAX_H);
}

static double eval_height(double x, double z) {
    double h = eval_base_terrain(x, z);
    int is_br = 0;
    double rd = road_dist(x, z, 0, &is_br);
    if (rd < 16.0 && h > 1.2) {
        double h_avg = 0.25 * (
            eval_base_terrain(x + 4.5, z) +
            eval_base_terrain(x - 4.5, z) +
            eval_base_terrain(x, z + 4.5) +
            eval_base_terrain(x, z - 4.5)
        );
        double w = 1.0 - smoothstep(5.0, 16.0, rd);
        h = lerpd(h, fmax(h_avg, 2.0), w * 0.72);
    }
    return clampd(h, MIN_H, MAX_H);
}

static float *g_hf = NULL;

static float sample_hf(double x, double z) {
    double u = clampd((x + HALF_WORLD) / WORLD_SIZE, 0.0, 1.0) * (H_RES - 1);
    double v = clampd((z + HALF_WORLD) / WORLD_SIZE, 0.0, 1.0) * (H_RES - 1);
    int x0 = (int)floor(u);
    int z0 = (int)floor(v);
    int x1 = x0 + 1 < H_RES ? x0 + 1 : x0;
    int z1 = z0 + 1 < H_RES ? z0 + 1 : z0;
    double fx = u - x0;
    double fz = v - z0;
    float h00 = g_hf[z0 * H_RES + x0];
    float h10 = g_hf[z0 * H_RES + x1];
    float h01 = g_hf[z1 * H_RES + x0];
    float h11 = g_hf[z1 * H_RES + x1];
    return (float)lerpd(lerpd(h00, h10, fx), lerpd(h01, h11, fx), fz);
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <out_dir>\n", argv[0]);
        return 1;
    }
    const char *out_dir = argv[1];
    init_roads();

    g_hf = (float *)malloc((size_t)H_RES * H_RES * sizeof(float));
    uint16_t *r16 = (uint16_t *)malloc((size_t)H_RES * H_RES * sizeof(uint16_t));
    float *col_hf = (float *)malloc((size_t)C_RES * C_RES * sizeof(float));
    if (!g_hf || !r16 || !col_hf) return 2;

    printf("Generating %dx%d heightmap...\n", H_RES, H_RES);
    for (int py = 0; py < H_RES; py++) {
        double z = -HALF_WORLD + ((double)py / (H_RES - 1)) * WORLD_SIZE;
        for (int px = 0; px < H_RES; px++) {
            double x = -HALF_WORLD + ((double)px / (H_RES - 1)) * WORLD_SIZE;
            g_hf[py * H_RES + px] = (float)eval_height(x, z);
        }
    }

    /* Multi-pass roadbed grading so highways are smooth, level cross-section, and car-friendly */
    float *tmp_hf = (float *)malloc((size_t)H_RES * H_RES * sizeof(float));
    if (tmp_hf) {
        for (int pass = 0; pass < 4; pass++) {
            memcpy(tmp_hf, g_hf, (size_t)H_RES * H_RES * sizeof(float));
            for (int py = 2; py < H_RES - 2; py++) {
                double z = -HALF_WORLD + ((double)py / (H_RES - 1)) * WORLD_SIZE;
                for (int px = 2; px < H_RES - 2; px++) {
                    double x = -HALF_WORLD + ((double)px / (H_RES - 1)) * WORLD_SIZE;
                    int is_br = 0;
                    double rd = road_dist(x, z, 0, &is_br);
                    if (rd < 16.0 && tmp_hf[py * H_RES + px] > 0.8f) {
                        double sum = 0.0;
                        for (int dz = -2; dz <= 2; dz++) {
                            for (int dx = -2; dx <= 2; dx++) {
                                sum += tmp_hf[(py + dz) * H_RES + (px + dx)];
                            }
                        }
                        double avg = sum / 25.0;
                        double w = 1.0 - smoothstep(6.0, 16.0, rd);
                        g_hf[py * H_RES + px] = (float)lerpd(tmp_hf[py * H_RES + px], avg, w * 0.85);
                    }
                }
            }
        }
        free(tmp_hf);
    }

    for (int i = 0; i < H_RES * H_RES; i++) {
        double norm = clampd(((double)g_hf[i] - MIN_H) / (MAX_H - MIN_H), 0.0, 1.0);
        r16[i] = (uint16_t)llround(norm * 65535.0);
    }

    /* Downsample exact stride-4 257x257 heightmap matching 256x256 terrain mesh */
    for (int cy = 0; cy < C_RES; cy++) {
        for (int cx = 0; cx < C_RES; cx++) {
            col_hf[cy * C_RES + cx] = g_hf[(cy * 4) * H_RES + (cx * 4)];
        }
    }

    char path[512];
    snprintf(path, sizeof(path), "%s/heightmap_1025.f32", out_dir);
    FILE *f = fopen(path, "wb");
    fwrite(g_hf, sizeof(float), H_RES * H_RES, f);
    fclose(f);

    snprintf(path, sizeof(path), "%s/terrain_collision_257.f32", out_dir);
    f = fopen(path, "wb");
    fwrite(col_hf, sizeof(float), C_RES * C_RES, f);
    fclose(f);
    free(col_hf);

    snprintf(path, sizeof(path), "%s/heightmap_1025.r16", out_dir);
    f = fopen(path, "wb");
    fwrite(r16, sizeof(uint16_t), H_RES * H_RES, f);
    fclose(f);

    printf("Generating %dx%d splatmap...\n", S_RES, S_RES);
    uint8_t *splat = (uint8_t *)malloc((size_t)S_RES * S_RES * 4);
    for (int py = 0; py < S_RES; py++) {
        double z = -HALF_WORLD + ((double)py / (S_RES - 1)) * WORLD_SIZE;
        for (int px = 0; px < S_RES; px++) {
            double x = -HALF_WORLD + ((double)px / (S_RES - 1)) * WORLD_SIZE;
            double h = sample_hf(x, z);
            double hx = sample_hf(x + 2.0, z) - sample_hf(x - 2.0, z);
            double hz = sample_hf(x, z + 2.0) - sample_hf(x, z - 2.0);
            double slope = hypot(hx, hz) / 4.0;

            int is_br = 0;
            double rd = road_dist(x, z, 0, &is_br);
            double w_road = (h > 0.8) ? (1.0 - smoothstep(4.2, 7.2, rd)) : 0.0;
            double w_sand = 1.0 - smoothstep(1.4, 4.6, h);
            double w_rock = smoothstep(0.42, 0.90, slope) * 0.9 + smoothstep(52.0, 76.0, h) * 0.4;
            w_rock = clampd(w_rock, 0.0, 1.0);
            double w_grass = clampd(1.0 - fmax(w_sand, w_rock), 0.1, 1.0);

            w_grass *= (1.0 - w_road);
            w_rock  *= (1.0 - w_road);
            w_sand  *= (1.0 - w_road);
            double tot = w_grass + w_rock + w_sand + w_road + 1e-6;
            size_t idx = ((size_t)py * S_RES + px) * 4;
            splat[idx + 0] = (uint8_t)llround(255.0 * w_grass / tot);
            splat[idx + 1] = (uint8_t)llround(255.0 * w_rock / tot);
            splat[idx + 2] = (uint8_t)llround(255.0 * w_sand / tot);
            splat[idx + 3] = (uint8_t)llround(255.0 * w_road / tot);
        }
    }
    snprintf(path, sizeof(path), "%s/splat_1024.rgba", out_dir);
    f = fopen(path, "wb");
    fwrite(splat, 1, (size_t)S_RES * S_RES * 4, f);
    fclose(f);
    free(splat);

    printf("Generating %dx%d realistic PUBG/FF albedo, normal, and hillshade...\n", T_RES, T_RES);
    uint8_t *albedo = (uint8_t *)malloc((size_t)T_RES * T_RES * 3);
    uint8_t *normal = (uint8_t *)malloc((size_t)T_RES * T_RES * 3);
    uint8_t *shade  = (uint8_t *)malloc((size_t)T_RES * T_RES * 3);

    double sx = -0.55, sy = 0.68, sz = -0.48;
    double slen = sqrt(sx*sx + sy*sy + sz*sz);
    sx /= slen; sy /= slen; sz /= slen;

    for (int py = 0; py < T_RES; py++) {
        double z = -HALF_WORLD + ((double)py / (T_RES - 1)) * WORLD_SIZE;
        for (int px = 0; px < T_RES; px++) {
            double x = -HALF_WORLD + ((double)px / (T_RES - 1)) * WORLD_SIZE;
            double h = sample_hf(x, z);
            double dhdx = (sample_hf(x + 2.0, z) - sample_hf(x - 2.0, z)) / 4.0;
            double dhdz = (sample_hf(x, z + 2.0) - sample_hf(x, z - 2.0)) / 4.0;

            double n_col = fbm(x * 0.025, z * 0.025, 4, 211);
            double n_dry = fbm(x * 0.011 + 8.3, z * 0.011 - 4.7, 3, 251);
            double n_fine = fbm(x * 0.22, z * 0.22, 3, 307);
            double n_micro = (fbm(x * 0.55, z * 0.55, 2, 353) - 0.5);

            /* Add fine micro-bump detail into normal map for crisp ground closeup */
            double nx = -(dhdx + n_micro * 0.14);
            double ny = 1.0;
            double nz = -(dhdz + (fbm(x * 0.55 + 4.1, z * 0.55 - 2.3, 2, 359) - 0.5) * 0.14);
            double nlen = sqrt(nx*nx + ny*ny + nz*nz);
            nx /= nlen; ny /= nlen; nz /= nlen;
            double slope = 1.0 - ny;

            size_t idx = ((size_t)py * T_RES + px) * 3;
            normal[idx + 0] = (uint8_t)clampd((nx * 0.5 + 0.5) * 255.0, 0.0, 255.0);
            normal[idx + 1] = (uint8_t)clampd((-nz * 0.5 + 0.5) * 255.0, 0.0, 255.0);
            normal[idx + 2] = (uint8_t)clampd((ny * 0.5 + 0.5) * 255.0, 0.0, 255.0);

            double r, g, b;
            if (h < 0.0) {
                double depth = clampd(-h / 15.0, 0.0, 1.0);
                r = lerpd(172.0, 26.0, smoothstep(0.0, 0.50, depth));
                g = lerpd(158.0, 74.0, smoothstep(0.0, 0.50, depth));
                b = lerpd(118.0, 92.0, smoothstep(0.0, 0.50, depth));
            } else {
                double sand_w = 1.0 - smoothstep(1.2, 4.6, h + (n_col - 0.5) * 1.4);
                double high_w = smoothstep(26.0, 72.0, h);
                double dry_patch = smoothstep(0.45, 0.72, n_dry);

                /* Rich PUBG Erangel / Free Fire olive-emerald grass + warm dry meadow patches */
                double grass_r = lerpd(46.0, 72.0, n_col) + (n_fine - 0.5) * 26.0 + n_micro * 14.0;
                double grass_g = lerpd(78.0, 102.0, n_col) + (n_fine - 0.5) * 28.0 + n_micro * 16.0;
                double grass_b = lerpd(32.0, 48.0, n_col) + (n_fine - 0.5) * 14.0;

                /* Warm golden-ochre dry soil/meadow patches */
                grass_r = lerpd(grass_r, 98.0 + n_fine * 24.0, dry_patch * 0.52);
                grass_g = lerpd(grass_g, 92.0 + n_fine * 18.0, dry_patch * 0.52);
                grass_b = lerpd(grass_b, 48.0 + n_fine * 12.0, dry_patch * 0.52);

                /* Highland alpine tint */
                grass_r = lerpd(grass_r, 84.0 + n_col * 20.0, high_w * 0.55);
                grass_g = lerpd(grass_g, 94.0 + n_col * 16.0, high_w * 0.55);
                grass_b = lerpd(grass_b, 58.0 + n_col * 12.0, high_w * 0.55);

                double farm_d = hypot(x - 520.0, z - 40.0);
                if (farm_d < 120.0) {
                    double fw = 1.0 - smoothstep(70.0, 120.0, farm_d);
                    double stripe = 0.5 + 0.5 * sin((x * 0.16 + z * 0.08));
                    grass_r = lerpd(grass_r, lerpd(76.0, 126.0, stripe), fw * 0.65);
                    grass_g = lerpd(grass_g, lerpd(98.0, 118.0, stripe), fw * 0.65);
                    grass_b = lerpd(grass_b, lerpd(38.0, 52.0, stripe), fw * 0.65);
                }

                double sr = 186.0 + (n_fine - 0.5) * 22.0;
                double sg = 168.0 + (n_fine - 0.5) * 20.0;
                double sb = 128.0 + (n_fine - 0.5) * 16.0;
                r = lerpd(grass_r, sr, sand_w);
                g = lerpd(grass_g, sg, sand_w);
                b = lerpd(grass_b, sb, sand_w);

                /* Crisp rocky basalt cliffs */
                double rock_w = smoothstep(0.09, 0.29, slope);
                double stria = 0.78 + 0.22 * sin(h * 1.45 + n_col * 5.0);
                double rr = (96.0 + n_fine * 32.0) * stria;
                double rg = (92.0 + n_fine * 28.0) * stria;
                double rb = (86.0 + n_fine * 24.0) * stria;
                r = lerpd(r, rr, rock_w);
                g = lerpd(g, rg, rock_w);
                b = lerpd(b, rb, rock_w);
            }

            /* Runway at Skyline Airfield (+420, -440) */
            {
                double rx = (x - 420.0) * 0.819 + (z + 440.0) * 0.573;
                double rz = -(x - 420.0) * 0.573 + (z + 440.0) * 0.819;
                if (fabs(rx) < 122.0 && fabs(rz) < 18.0) {
                    r = 52.0 + n_fine * 14.0;
                    g = 55.0 + n_fine * 14.0;
                    b = 58.0 + n_fine * 14.0;
                    if (fabs(rz) < 1.3 && fmod(fabs(rx), 16.0) < 9.0) {
                        r = 212.0; g = 208.0; b = 196.0;
                    }
                    if (fabs(fabs(rz) - 15.5) < 1.0) {
                        r = 198.0; g = 195.0; b = 185.0;
                    }
                }
            }

            /* Town Plaza, Training Ground & Port Coral concrete pads */
            {
                double d_town = hypot(x - 40.0, z - 330.0);
                if (d_town < 85.0) {
                    double tw = 1.0 - smoothstep(65.0, 85.0, d_town);
                    r = lerpd(r, 114.0 + n_fine * 22.0, tw * 0.72);
                    g = lerpd(g, 110.0 + n_fine * 20.0, tw * 0.72);
                    b = lerpd(b, 102.0 + n_fine * 18.0, tw * 0.72);
                }
                double d_train = hypot(x + 260.0, z - 120.0);
                if (d_train < 65.0) {
                    double trw = 1.0 - smoothstep(48.0, 65.0, d_train);
                    r = lerpd(r, 108.0 + n_fine * 20.0, trw * 0.85);
                    g = lerpd(g, 104.0 + n_fine * 18.0, trw * 0.85);
                    b = lerpd(b, 94.0 + n_fine * 16.0, trw * 0.85);
                }
                double d_port = hypot((x + 580.0)/88.0, (z - 640.0)/68.0);
                if (d_port < 1.0 && h > 1.5) {
                    double pw = 1.0 - smoothstep(0.72, 1.0, d_port);
                    r = lerpd(r, 108.0 + n_fine * 18.0, pw);
                    g = lerpd(g, 110.0 + n_fine * 18.0, pw);
                    b = lerpd(b, 114.0 + n_fine * 18.0, pw);
                }
            }

            /* Asphalt roads with gravel/dirt shoulder + white edge lines + dashed yellow center */
            if (h > 0.6) {
                int is_br = 0;
                double rd = road_dist(x, z, 0, &is_br);
                if (rd < 9.5) {
                    double sh_w = 1.0 - smoothstep(5.5, 9.5, rd);
                    r = lerpd(r, 104.0 + n_fine * 20.0, sh_w * 0.75);
                    g = lerpd(g, 94.0 + n_fine * 18.0, sh_w * 0.75);
                    b = lerpd(b, 74.0 + n_fine * 14.0, sh_w * 0.75);
                }
                if (rd < 5.6) {
                    double rw = 1.0 - smoothstep(4.2, 5.6, rd);
                    double ar = 50.0 + n_fine * 16.0;
                    double ag = 52.0 + n_fine * 16.0;
                    double ab = 56.0 + n_fine * 16.0;
                    if (rd < 0.45 && fmod(fabs(x + z), 14.0) < 7.5) {
                        ar = 208.0; ag = 175.0; ab = 64.0;
                    } else if (fabs(rd - 3.9) < 0.30) {
                        ar = 195.0; ag = 195.0; ab = 190.0;
                    }
                    r = lerpd(r, ar, rw);
                    g = lerpd(g, ag, rw);
                    b = lerpd(b, ab, rw);
                }
            }

            albedo[idx + 0] = (uint8_t)clampd(r, 0.0, 255.0);
            albedo[idx + 1] = (uint8_t)clampd(g, 0.0, 255.0);
            albedo[idx + 2] = (uint8_t)clampd(b, 0.0, 255.0);

            double diff = clampd(nx * sx + ny * sy + nz * sz, 0.0, 1.0);
            double lit = 0.45 + 0.72 * diff;
            double sr_c = r * lit;
            double sg_c = g * lit;
            double sb_c = b * lit;

            double rwx = x + (fbm(x * 0.012, z * 0.012, 3, 601) - 0.5) * 75.0;
            double rwz = z + (fbm(x * 0.012 + 9.0, z * 0.012 - 5.0, 3, 607) - 0.5) * 75.0;
            double res_d = hypot((rwx + 485.0) / 135.0, (rwz + 475.0) / 115.0);

            if (h < 0.0) {
                double depth = clampd(-h / 13.0, 0.0, 1.0);
                double wr = lerpd(24.0,  10.0, smoothstep(0.0, 0.80, depth));
                double wg = lerpd(172.0, 58.0, smoothstep(0.0, 0.80, depth));
                double wb = lerpd(182.0, 108.0, smoothstep(0.0, 0.80, depth));
                double alpha = smoothstep(-0.1, 4.0, -h) * 0.74 + 0.22;
                sr_c = lerpd(sr_c, wr, alpha);
                sg_c = lerpd(sg_c, wg, alpha);
                sb_c = lerpd(sb_c, wb, alpha);
                if (h > -0.75) {
                    double foam = (1.0 - smoothstep(0.0, 0.75, -h)) * 0.55;
                    sr_c = lerpd(sr_c, 226.0, foam);
                    sg_c = lerpd(sg_c, 240.0, foam);
                    sb_c = lerpd(sb_c, 244.0, foam);
                }
            } else if (res_d < 1.05 && h < 14.0) {
                double depth = clampd((14.0 - h) / 8.0, 0.0, 1.0);
                sr_c = lerpd(sr_c, 22.0, 0.65 + 0.25 * depth);
                sg_c = lerpd(sg_c, 134.0, 0.65 + 0.25 * depth);
                sb_c = lerpd(sb_c, 152.0, 0.65 + 0.25 * depth);
            }

            if (h > 1.0) {
                double mod10 = fmod(h, 10.0);
                if (mod10 < 0.35) {
                    sr_c *= 0.89;
                    sg_c *= 0.89;
                    sb_c *= 0.89;
                }
            }

            shade[idx + 0] = (uint8_t)clampd(sr_c, 0.0, 255.0);
            shade[idx + 1] = (uint8_t)clampd(sg_c, 0.0, 255.0);
            shade[idx + 2] = (uint8_t)clampd(sb_c, 0.0, 255.0);
        }
    }

    snprintf(path, sizeof(path), "%s/albedo_2048.rgb", out_dir);
    f = fopen(path, "wb");
    fwrite(albedo, 1, (size_t)T_RES * T_RES * 3, f);
    fclose(f);

    snprintf(path, sizeof(path), "%s/normal_2048.rgb", out_dir);
    f = fopen(path, "wb");
    fwrite(normal, 1, (size_t)T_RES * T_RES * 3, f);
    fclose(f);

    snprintf(path, sizeof(path), "%s/shade_2048.rgb", out_dir);
    f = fopen(path, "wb");
    fwrite(shade, 1, (size_t)T_RES * T_RES * 3, f);
    fclose(f);

    free(albedo);
    free(normal);
    free(shade);
    free(g_hf);
    free(r16);
    printf("Done terrain_gen.\n");
    return 0;
}
