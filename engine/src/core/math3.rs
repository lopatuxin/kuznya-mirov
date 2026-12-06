//! Мелкая трёхмерная арифметика для камеры, лучей и тени: векторы в `f64` (ход игры и мышь),
//! матрицы в `f32` по столбцам — так их читает видеокарта (`mat4x4<f32>` в WGSL).

pub type Vec3 = [f64; 3];

/// Матрица 4×4 по столбцам: `m[столбец][строка]`.
pub type Mat4 = [[f32; 4]; 4];

pub fn dot(a: Vec3, b: Vec3) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

pub fn add(a: Vec3, b: Vec3) -> Vec3 {
    [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
}

pub fn sub(a: Vec3, b: Vec3) -> Vec3 {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}

pub fn scale(a: Vec3, k: f64) -> Vec3 {
    [a[0] * k, a[1] * k, a[2] * k]
}

pub fn cross(a: Vec3, b: Vec3) -> Vec3 {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

pub fn normalize(a: Vec3) -> Vec3 {
    let len = dot(a, a).sqrt();
    if len == 0.0 { a } else { scale(a, 1.0 / len) }
}

pub const IDENTITY: Mat4 = [
    [1.0, 0.0, 0.0, 0.0],
    [0.0, 1.0, 0.0, 0.0],
    [0.0, 0.0, 1.0, 0.0],
    [0.0, 0.0, 0.0, 1.0],
];

/// `a * b`: сначала действует `b`, потом `a`.
pub fn mul(a: &Mat4, b: &Mat4) -> Mat4 {
    let mut out = [[0.0_f32; 4]; 4];
    for (col, out_col) in out.iter_mut().enumerate() {
        for (row, cell) in out_col.iter_mut().enumerate() {
            *cell = (0..4).map(|k| a[k][row] * b[col][k]).sum();
        }
    }
    out
}

/// Вид: камера в `eye`, оси `right`, `up`, `forward` (единичные, взаимно перпендикулярные);
/// в её пространстве взгляд идёт вдоль −Z.
pub fn view(eye: Vec3, right: Vec3, up: Vec3, forward: Vec3) -> Mat4 {
    let back = scale(forward, -1.0);
    let row = |axis: Vec3| [axis[0] as f32, axis[1] as f32, axis[2] as f32];
    let (r, u, b) = (row(right), row(up), row(back));
    [
        [r[0], u[0], b[0], 0.0],
        [r[1], u[1], b[1], 0.0],
        [r[2], u[2], b[2], 0.0],
        [
            -dot(right, eye) as f32,
            -dot(up, eye) as f32,
            -dot(back, eye) as f32,
            1.0,
        ],
    ]
}

/// Перспектива с глубиной `0..1` (WebGPU): `fov_y` — угол по высоте в радианах.
pub fn perspective(fov_y: f64, aspect: f64, near: f64, far: f64) -> Mat4 {
    let f = 1.0 / (fov_y / 2.0).tan();
    let range = near - far;
    [
        [(f / aspect) as f32, 0.0, 0.0, 0.0],
        [0.0, f as f32, 0.0, 0.0],
        [0.0, 0.0, (far / range) as f32, -1.0],
        [0.0, 0.0, (near * far / range) as f32, 0.0],
    ]
}

/// Прямоугольная проекция с глубиной `0..1`: пространство камеры `[left, right] × [bottom, top]`,
/// вдоль взгляда (−Z) от `near` до `far`.
pub fn ortho(left: f64, right: f64, bottom: f64, top: f64, near: f64, far: f64) -> Mat4 {
    let (w, h, d) = (right - left, top - bottom, near - far);
    [
        [(2.0 / w) as f32, 0.0, 0.0, 0.0],
        [0.0, (2.0 / h) as f32, 0.0, 0.0],
        [0.0, 0.0, (1.0 / d) as f32, 0.0],
        [
            (-(right + left) / w) as f32,
            (-(top + bottom) / h) as f32,
            (near / d) as f32,
            1.0,
        ],
    ]
}

/// `m * (x, y, z, 1)`, обе части делятся на `w`: точка в пространстве выреза после проекции.
pub fn transform_point(m: &Mat4, p: Vec3) -> [f64; 4] {
    let v = [p[0] as f32, p[1] as f32, p[2] as f32, 1.0];
    let out: [f32; 4] = std::array::from_fn(|row| (0..4).map(|k| m[k][row] * v[k]).sum());
    [out[0] as f64, out[1] as f64, out[2] as f64, out[3] as f64]
}

/// Шесть плоскостей усечённой пирамиды (или коробки) в осях мира для матрицы проекции с глубиной `0..1`.
/// Точка `(x, y, z)` внутри объёма удовлетворяет `a*x + b*y + c*z + d >= 0` для каждой плоскости.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Frustum {
    planes: [[f32; 4]; 6],
}

impl Frustum {
    pub fn from_mat4(m: &Mat4) -> Frustum {
        let row = |r: usize| [m[0][r], m[1][r], m[2][r], m[3][r]];
        let (r0, r1, r2, r3) = (row(0), row(1), row(2), row(3));
        let add = |a: [f32; 4], b: [f32; 4]| [a[0] + b[0], a[1] + b[1], a[2] + b[2], a[3] + b[3]];
        let sub = |a: [f32; 4], b: [f32; 4]| [a[0] - b[0], a[1] - b[1], a[2] - b[2], a[3] - b[3]];
        Frustum {
            planes: [
                add(r3, r0),
                sub(r3, r0),
                add(r3, r1),
                sub(r3, r1),
                r2,
                sub(r3, r2),
            ],
        }
    }

    pub fn intersects_aabb(&self, min: [f32; 3], max: [f32; 3]) -> bool {
        if !min.iter().chain(&max).all(|v| v.is_finite()) {
            return true;
        }
        for p in &self.planes {
            let px = if p[0] >= 0.0 { max[0] } else { min[0] };
            let py = if p[1] >= 0.0 { max[1] } else { min[1] };
            let pz = if p[2] >= 0.0 { max[2] } else { min[2] };
            if p[0] * px + p[1] * py + p[2] * pz + p[3] < 0.0 {
                return false;
            }
        }
        true
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn identity_is_neutral_for_products() {
        let m = perspective(0.6, 1.5, 0.1, 100.0);
        assert_eq!(mul(&IDENTITY, &m), m);
        assert_eq!(mul(&m, &IDENTITY), m);
    }

    #[test]
    fn perspective_maps_the_near_and_far_planes_to_depth_zero_and_one() {
        let m = perspective(0.6, 1.0, 0.5, 50.0);
        let near = transform_point(&m, [0.0, 0.0, -0.5]);
        let far = transform_point(&m, [0.0, 0.0, -50.0]);
        assert!((near[2] / near[3]).abs() < 1e-5, "{near:?}");
        assert!((far[2] / far[3] - 1.0).abs() < 1e-5, "{far:?}");
    }

    #[test]
    fn ortho_maps_the_box_corners_to_the_clip_cube() {
        let m = ortho(-2.0, 4.0, -1.0, 3.0, 1.0, 9.0);
        let a = transform_point(&m, [-2.0, -1.0, -1.0]);
        let b = transform_point(&m, [4.0, 3.0, -9.0]);
        for (got, want) in a.iter().zip([-1.0, -1.0, 0.0, 1.0]) {
            assert!((got - want).abs() < 1e-6, "{a:?}");
        }
        for (got, want) in b.iter().zip([1.0, 1.0, 1.0, 1.0]) {
            assert!((got - want).abs() < 1e-6, "{b:?}");
        }
    }

    #[test]
    fn frustum_accepts_inside_straddling_and_enclosing_boxes_and_rejects_outside_ones() {
        let proj = perspective(0.8, 1.5, 1.0, 20.0);
        let frustum = Frustum::from_mat4(&proj);
        assert!(frustum.intersects_aabb([-0.5, -0.5, -10.0], [0.5, 0.5, -9.0]));
        assert!(frustum.intersects_aabb([-100.0, -100.0, -100.0], [100.0, 100.0, 100.0]));
        assert!(frustum.intersects_aabb([-5.0, -0.2, -5.0], [5.0, 0.2, -4.5]));
        assert!(!frustum.intersects_aabb([-0.5, -0.5, 1.0], [0.5, 0.5, 2.0]));
        assert!(!frustum.intersects_aabb([-0.5, -0.5, -0.5], [0.5, 0.5, -0.1]));
        assert!(!frustum.intersects_aabb([-0.5, -0.5, -30.0], [0.5, 0.5, -21.0]));
        assert!(!frustum.intersects_aabb([20.0, -0.5, -5.0], [22.0, 0.5, -4.0]));
        assert!(!frustum.intersects_aabb([-22.0, -0.5, -5.0], [-20.0, 0.5, -4.0]));
        assert!(!frustum.intersects_aabb([-0.5, 20.0, -5.0], [0.5, 22.0, -4.0]));
        assert!(!frustum.intersects_aabb([-0.5, -22.0, -5.0], [0.5, -20.0, -4.0]));
        assert!(frustum.intersects_aabb([f32::NAN, 0.0, 0.0], [1.0, 1.0, 1.0]));
    }

    #[test]
    fn ortho_frustum_matches_clip_box_boundaries() {
        let proj = ortho(-2.0, 4.0, -1.0, 3.0, 1.0, 9.0);
        let frustum = Frustum::from_mat4(&proj);
        assert!(frustum.intersects_aabb([3.9, 2.9, -8.9], [5.0, 4.0, -8.5]));
        assert!(!frustum.intersects_aabb([4.1, 0.0, -5.0], [5.0, 1.0, -4.0]));
        assert!(!frustum.intersects_aabb([-4.0, 0.0, -5.0], [-2.1, 1.0, -4.0]));
        assert!(!frustum.intersects_aabb([0.0, 0.0, -0.9], [1.0, 1.0, 0.0]));
        assert!(!frustum.intersects_aabb([0.0, 0.0, -10.0], [1.0, 1.0, -9.1]));
    }
}
