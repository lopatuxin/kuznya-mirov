# Shared dimensions, camera, lighting, and dead-matte Slavic autumn riparian palette
# for the Byliny river flora & river details kit ("Заросший тракт", речка у Калинового моста —
# harmonizing with `overview_v1.jpg`, `gameplay_ref_v1.jpg`, `river_rocks`, `forest`, and `farmstead_flora`).

SCENE = "Byliny_River_Flora"

CAMERA = {"elev": 55, "az": 0, "px_per_m": 60.0}
LIGHT = {
    "sun_az": -68,
    "sun_el": 34,
    "sun": 0.930,
    "sky": 0.48,
    "sun_color": "#ffe2b0",
    "sky_color": "#b0c8c6",
    "ground": "#4d5932",
}

# Dead-matte Slavic woodland river palette: deeper damp emerald-olive near water transitioning
# smoothly into autumn ochre-gold birches, muted silvery-olive willows, dark velvet cattails,
# and weathered mossy driftwood (zero neon saturation, zero plastic specular shine).
PALETTE = {
    # Cattails & tall river reeds (рогоз и камыш)
    "reed_root": "#2b3b20",
    "reed_mid": "#475c2c",
    "reed_tip": "#7c773d",
    "reed_dry": "#96834a",
    "cattail_stalk": "#425229",
    "cattail_head_dark": "#2d1d14",
    "cattail_head_mid": "#4a3020",
    "cattail_spike": "#6d593b",
    # Riverbank sedge & rush (береговая осока и ситник)
    "sedge_deep": "#243a1f",
    "sedge_mid": "#3f5929",
    "sedge_light": "#617034",
    "sedge_dry": "#8f7d43",
    "sedge_plume": "#7b653c",
    # Damp shaded woodland fern (прибрежный папоротник)
    "fern_deep": "#1f371c",
    "fern_mid": "#365425",
    "fern_tip": "#586d31",
    "fern_rachis": "#2d3b1d",
    # Floating water-lily pads & yellow water-lily (кувшинки и кубышки)
    "lily_deep": "#1e3721",
    "lily_mid": "#314e2a",
    "lily_edge": "#4c542b",
    "lily_bronze": "#5d4329",
    "lily_vein": "#456333",
    "flower_outer": "#b59d46",
    "flower_inner": "#d8c468",
    "flower_center": "#b87a24",
    # Weeping willow / osier (прибрежная ива / ивняк)
    "willow_twig": "#4e412c",
    "willow_shoot": "#655b33",
    "willow_deep": "#2d4326",
    "willow_mid": "#475f32",
    "willow_silver": "#647649",
    "willow_gold": "#8c823b",
    # White-barked Slavic birch (белоствольная берёза)
    "birch_twig": "#3c2e24",
    "birch_deep": "#435629",
    "birch_mid": "#687631",
    "birch_gold": "#9e8836",
    "birch_ochre": "#b59138",
    "birch_russet": "#995c2a",
    # Driftwood, moss & river details
    "driftwood_dark": "#383027",
    "driftwood_mid": "#5c5043",
    "driftwood_bleached": "#7e7365",
    "moss_dark": "#273b1d",
    "moss_mid": "#445d2a",
    "moss_tip": "#637234",
}

KIT_SPECS = {
    "river_cattails_01": {
        "label": "Рогоз и прибрежный камыш",
        "height": 1.62,
        "radius": 0.62,
        "sway": 0.62,
        "solid": False,
        "budget_tris": 2800,
    },
    "river_sedge_01": {
        "label": "Береговая осока",
        "height": 0.72,
        "radius": 0.62,
        "sway": 0.68,
        "solid": False,
        "budget_tris": 1800,
    },
    "river_fern_cluster_01": {
        "label": "Прибрежный папоротник",
        "height": 0.66,
        "radius": 0.68,
        "sway": 0.56,
        "solid": False,
        "budget_tris": 1800,
    },
    "river_lily_pads_01": {
        "label": "Кувшинки и кубышки",
        "height": 0.14,
        "radius": 0.85,
        "sway": 0.0,
        "solid": False,
        "budget_tris": 900,
    },
    "river_willow_bush_01": {
        "label": "Прибрежный ивняк",
        "height": 2.25,
        "radius": 1.45,
        "sway": 0.40,
        "solid": False,
        "budget_tris": 4600,
    },
    "river_willow_tree_01": {
        "label": "Раскидистая прибрежная ива",
        "height": 6.80,
        "radius": 3.35,
        "sway": 0.27,
        "solid": False,
        "budget_tris": 9600,
    },
    "river_birch_01": {
        "label": "Белоствольная осенняя берёза",
        "height": 8.60,
        "radius": 2.45,
        "sway": 0.31,
        "solid": False,
        "budget_tris": 9200,
    },
    "river_driftwood_log_01": {
        "label": "Поваленное мшистое бревно в реке",
        "height": 0.82,
        "radius": 1.95,
        "sway": 0.0,
        "solid": True,
        "budget_tris": 4200,
    },
    "river_snag_roots_01": {
        "label": "Речная коряга-выворотень",
        "height": 1.22,
        "radius": 1.15,
        "sway": 0.0,
        "solid": True,
        "budget_tris": 4600,
    },
    "river_pebble_cluster_01": {
        "label": "Россыпь мокрых береговых камней",
        "height": 0.44,
        "radius": 0.92,
        "sway": 0.0,
        "solid": False,
        "budget_tris": 2400,
    },
    "river_ford_post_01": {
        "label": "Деревянные колья-вехи у брода",
        "height": 1.38,
        "radius": 0.55,
        "sway": 0.0,
        "solid": True,
        "budget_tris": 2600,
    },
}
