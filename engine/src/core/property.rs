use std::collections::HashMap;
use std::sync::Arc;

use super::clouds::CloudMisfit;
use super::imprints::StampTable;
use super::model::ModelTable;
use super::road_kinds::RoadKindTable;
use super::terrain::Terrain;
use super::value::{ImageId, PropKind, Value};

pub type PropertyId = u16;

pub const POSITION: PropertyId = 0;
pub const SIZE: PropertyId = 1;
pub const VELOCITY: PropertyId = 2;
pub const GRID: PropertyId = 3;
pub const COLLIDES: PropertyId = 4;
pub const COLOR: PropertyId = 5;
pub const LAYER: PropertyId = 6;
pub const KEYS: PropertyId = 7;
pub const LIFETIME: PropertyId = 8;
pub const NAME: PropertyId = 9;
pub const IMAGE: PropertyId = 10;
pub const OPACITY: PropertyId = 11;
pub const ROTATION: PropertyId = 12;
pub const FOLLOW_MOUSE: PropertyId = 13;
/// «Камера и мышь в мире», требование 33: новые свойства движка добавлены в конец `BUILTINS` —
/// номера прежних свойств не сдвигаются.
pub const CAMERA_FOLLOWS: PropertyId = 14;
pub const WALK_TO: PropertyId = 15;
pub const WALK_SPEED: PropertyId = 16;
pub const ON_CLICK: PropertyId = 17;
pub const FLIP_X: PropertyId = 18;
pub const SHAPE: PropertyId = 19;
pub const HEIGHT: PropertyId = 20;
/// «Рельеф»: настил — мост, помост, ступень лестницы.
pub const DECK: PropertyId = 21;
/// «Мир на экране» → «Слои глубины»: доля сдвига камеры, на которую объект уходит по экрану.
pub const PARALLAX: PropertyId = 22;
/// «Слои глубины»: повтор рисунка объекта влево и вправо до краёв окна.
pub const REPEAT_X: PropertyId = 23;
/// «Ветер и частицы» → «Качание»: гибкость объекта в клетках — на сколько уходит вбок верх рисунка
/// при ровном ветре в одну клетку в секунду.
pub const SWAY: PropertyId = 24;
/// «Ветер и частицы» → «Частицы»: девять свойств дыма, искр и листопада; пух и бабочки — в конце списка.
pub const SMOKE: PropertyId = 25;
pub const SMOKE_HEIGHT: PropertyId = 26;
pub const SMOKE_COLOR: PropertyId = 27;
pub const SPARKS: PropertyId = 28;
pub const SPARKS_REACH: PropertyId = 29;
pub const SPARKS_DIRECTION: PropertyId = 30;
pub const SPARKS_SPREAD: PropertyId = 31;
pub const LEAF_FALL: PropertyId = 32;
pub const LEAF_COLOR: PropertyId = 33;
/// «Ветер и частицы» → «Облака»: сколько облаков на небе и из каких картинок они.
pub const CLOUDS: PropertyId = 34;
pub const CLOUD_IMAGES: PropertyId = 35;
/// «Огонь»: сила пламени, его цвет, яркость ореола, высота кучи углей и их тление.
pub const FIRE: PropertyId = 36;
pub const FIRE_COLOR: PropertyId = 37;
pub const FIRE_GLOW: PropertyId = 38;
pub const FIRE_COALS: PropertyId = 39;
pub const FIRE_SMOLDER: PropertyId = 40;
/// «Правила игры» → «Бег и прыжок»: числа героя плоской сцены, клавиши бега и прыжка и признак земли,
/// который пишет только движок.
pub const RUN_SPEED: PropertyId = 41;
pub const JUMP_HEIGHT: PropertyId = 42;
pub const JUMP_TIME: PropertyId = 43;
pub const HOLD_LEFT: PropertyId = 44;
pub const HOLD_RIGHT: PropertyId = 45;
pub const HOLD_JUMP: PropertyId = 46;
pub const ON_GROUND: PropertyId = 47;
/// «Правила игры» → «Езда по дорогам»: признак дороги, её предельная скорость, точка назначения машины
/// и скорость машины.
pub const ROAD: PropertyId = 48;
pub const ROAD_SPEED: PropertyId = 49;
pub const DRIVE_TO: PropertyId = 50;
pub const DRIVE_SPEED: PropertyId = 51;
/// «Трёхмерная сцена» → «Модели и движения»: имя модели из `files.models`, которую рисует объект.
pub const MODEL: PropertyId = 52;
/// «Исполнение игры» → «Шаг и кадр»: скорость времени мира, число от 0 до `MAX_TIME_SCALE`.
pub const TIME_SCALE: PropertyId = 53;
/// «Трёхмерная сцена» → «Вид дороги»: имя вида из `scene.road_kinds`, кусками которого рисуется дорога.
pub const ROAD_KIND: PropertyId = 54;
/// «Ветер и частицы» → «Пух», «Бабочки»: плотность и цвет пуха, сколько бабочек и их цвет.
pub const FLUFF: PropertyId = 55;
pub const FLUFF_COLOR: PropertyId = 56;
pub const BUTTERFLIES: PropertyId = 57;
pub const BUTTERFLY_COLOR: PropertyId = 58;
/// «Правила игры» → «Езда по дорогам»: изгиб оси дороги в градусах — ось становится дугой окружности.
pub const BEND: PropertyId = 59;
/// «Трёхмерная сцена» → «Объект в объёме»: куда смотрит вид объекта, в градусах по мере `rotation`; место на
/// земле от него не поворачивается.
pub const FACING: PropertyId = 60;
/// «Трёхмерная сцена» → «Модели и движения»: имя движения модели, которое играет объект.
pub const ANIMATION: PropertyId = 61;
/// «Правила игры» → «Лазание»: просьба полезть по лестнице, признак «лезет» (его пишет только движок) и скорость
/// подъёма в клетках в секунду по высоте.
pub const CLIMB: PropertyId = 62;
pub const CLIMBING: PropertyId = 63;
pub const CLIMB_SPEED: PropertyId = 64;
/// «Движения» → «Предмет в руках»: имя модели предмета, который держит объект.
pub const HOLD: PropertyId = 65;
/// «Движения» → «Одежда и доспехи»: имена моделей одежды и доспехов на скелете объекта.
pub const OUTFIT: PropertyId = 66;

/// Наибольшая скорость времени.
pub const MAX_TIME_SCALE: f64 = 16.0;

/// Свойства частиц: только плоская сцена, только объекту с `position` и `size`, без `repeat_x`.
pub const PARTICLE_PROPERTIES: [PropertyId; 13] = [
    SMOKE,
    SMOKE_HEIGHT,
    SMOKE_COLOR,
    SPARKS,
    SPARKS_REACH,
    SPARKS_DIRECTION,
    SPARKS_SPREAD,
    LEAF_FALL,
    LEAF_COLOR,
    FLUFF,
    FLUFF_COLOR,
    BUTTERFLIES,
    BUTTERFLY_COLOR,
];

/// Свойства облаков: только плоская сцена, только объекту с `position`, `size` и `repeat_x`.
pub const CLOUD_PROPERTIES: [PropertyId; 2] = [CLOUDS, CLOUD_IMAGES];

/// Свойства огня: только плоская сцена, только объекту с `position` и `size`, без `repeat_x`.
pub const FIRE_PROPERTIES: [PropertyId; 5] =
    [FIRE, FIRE_COLOR, FIRE_GLOW, FIRE_COALS, FIRE_SMOLDER];

const BUILTINS: &[(&str, PropKind)] = &[
    ("position", PropKind::Vec2),
    ("size", PropKind::Vec2),
    ("velocity", PropKind::Vec2),
    ("grid", PropKind::Grid),
    ("collides", PropKind::Flag),
    ("color", PropKind::Color),
    ("layer", PropKind::Layer),
    ("keys", PropKind::Keys),
    ("lifetime", PropKind::Time),
    ("name", PropKind::Text),
    ("image", PropKind::Image),
    ("opacity", PropKind::Number),
    ("rotation", PropKind::Rotation),
    ("follow_mouse", PropKind::FollowMouse),
    ("camera_follows", PropKind::Flag),
    ("walk_to", PropKind::Vec2),
    ("walk_speed", PropKind::Number),
    ("on_click", PropKind::OnClick),
    ("flip_x", PropKind::Flag),
    ("shape", PropKind::Shape),
    ("height", PropKind::Number),
    ("deck", PropKind::Flag),
    ("parallax", PropKind::Number),
    ("repeat_x", PropKind::Flag),
    ("sway", PropKind::Number),
    ("smoke", PropKind::Number),
    ("smoke_height", PropKind::Number),
    ("smoke_color", PropKind::Color),
    ("sparks", PropKind::Number),
    ("sparks_reach", PropKind::Number),
    ("sparks_direction", PropKind::Number),
    ("sparks_spread", PropKind::Number),
    ("leaf_fall", PropKind::Number),
    ("leaf_color", PropKind::Color),
    ("clouds", PropKind::Number),
    ("cloud_images", PropKind::ImageList),
    ("fire", PropKind::Number),
    ("fire_color", PropKind::Color),
    ("fire_glow", PropKind::Number),
    ("fire_coals", PropKind::Number),
    ("fire_smolder", PropKind::Number),
    ("run_speed", PropKind::Number),
    ("jump_height", PropKind::Number),
    ("jump_time", PropKind::Number),
    ("hold_left", PropKind::Flag),
    ("hold_right", PropKind::Flag),
    ("hold_jump", PropKind::Flag),
    ("on_ground", PropKind::Flag),
    ("road", PropKind::Flag),
    ("road_speed", PropKind::Number),
    ("drive_to", PropKind::Vec2),
    ("drive_speed", PropKind::Number),
    ("model", PropKind::Text),
    ("time_scale", PropKind::Number),
    ("road_kind", PropKind::Text),
    ("fluff", PropKind::Number),
    ("fluff_color", PropKind::Color),
    ("butterflies", PropKind::Number),
    ("butterfly_color", PropKind::Color),
    ("bend", PropKind::Number),
    ("facing", PropKind::Rotation),
    ("animation", PropKind::Text),
    ("climb", PropKind::Flag),
    ("climbing", PropKind::Flag),
    ("climb_speed", PropKind::Number),
    ("hold", PropKind::Hold),
    ("outfit", PropKind::Outfit),
];

#[derive(Debug, Clone)]
pub struct PropertyDef {
    pub name: String,
    pub kind: PropKind,
    pub builtin: bool,
}

#[derive(Debug, Clone, Default)]
pub struct PropertyTable {
    defs: Vec<PropertyDef>,
    by_name: HashMap<String, PropertyId>,
    /// «Трёхмерная сцена»: сцена игры трёхмерная (`scene.camera`). От этого зависит, что значит
    /// `rotation` и можно ли `shape`/`height`, — таблицу свойств видят все места, что читают и
    /// пишут значения (файлы, правка на ходу, код), поэтому знать это ей.
    three_d: bool,
    /// «Рельеф»: земля трёхмерной сцены — та же таблица, что знает про `three_d`, отдаёт её каждому
    /// миру, который строится по этим свойствам.
    terrain: Option<Arc<Terrain>>,
    /// «Лепка рельефа»: штампы `files.stamps` — по ним ставятся отпечатки файла рельефа и правки редактора.
    stamps: StampTable,
    /// «Ветер и частицы» → «Облака»: по номеру картинки — чем она не годится облакам; пусто, пока игра не
    /// загружена, и тогда годится любая. Таблицу свойств видят все места, что пишут `cloud_images`.
    cloud_misfits: Vec<Option<CloudMisfit>>,
    /// «Трёхмерная сцена» → «Модели и движения»: модели `files.models` — по ним проверяется `model` и рисуется
    /// объект; таблицу видят все миры, что строятся по этим свойствам.
    models: Arc<ModelTable>,
    /// «Трёхмерная сцена» → «Вид дороги»: виды дорог `scene.road_kinds` — по ним проверяется `road_kind` и
    /// кладутся куски; таблицу видят все миры, что строятся по этим свойствам.
    road_kinds: Arc<RoadKindTable>,
    max_objects_exempt_flag: Option<PropertyId>,
}

impl PropertyTable {
    pub fn new() -> Self {
        let mut table = PropertyTable {
            defs: Vec::with_capacity(BUILTINS.len()),
            by_name: HashMap::with_capacity(BUILTINS.len()),
            three_d: false,
            terrain: None,
            stamps: StampTable::default(),
            cloud_misfits: Vec::new(),
            models: Arc::default(),
            road_kinds: Arc::default(),
            max_objects_exempt_flag: None,
        };
        for (name, kind) in BUILTINS {
            let id = table.defs.len() as PropertyId;
            table.defs.push(PropertyDef {
                name: (*name).to_string(),
                kind: *kind,
                builtin: true,
            });
            table.by_name.insert((*name).to_string(), id);
        }
        table
    }

    /// Registers an author-declared property. Returns `Err` with the already-taken id
    /// when the name collides with a builtin or an already-declared property.
    pub fn declare_author(&mut self, name: &str, kind: PropKind) -> Result<PropertyId, PropertyId> {
        if let Some(&existing) = self.by_name.get(name) {
            return Err(existing);
        }
        let id = self.defs.len() as PropertyId;
        self.defs.push(PropertyDef {
            name: name.to_string(),
            kind,
            builtin: false,
        });
        self.by_name.insert(name.to_string(), id);
        Ok(id)
    }

    pub fn set_three_d(&mut self, three_d: bool) {
        self.three_d = three_d;
    }

    pub(crate) fn set_max_objects_exempt_flag(&mut self, flag: PropertyId) {
        self.max_objects_exempt_flag = Some(flag);
    }

    pub(crate) fn max_objects_exempt_flag(&self) -> Option<PropertyId> {
        self.max_objects_exempt_flag
    }

    pub(crate) fn exempt_from_object_limit(&self, values: &[(PropertyId, Value)]) -> bool {
        let Some(flag) = self.max_objects_exempt_flag else {
            return false;
        };
        !values.iter().any(|(prop, _)| *prop == POSITION)
            && values
                .iter()
                .any(|(prop, value)| *prop == flag && matches!(value, Value::Flag(true)))
    }

    pub fn three_d(&self) -> bool {
        self.three_d
    }

    pub fn set_terrain(&mut self, terrain: Terrain) {
        self.terrain = Some(Arc::new(terrain));
    }

    pub fn terrain(&self) -> Option<&Arc<Terrain>> {
        self.terrain.as_ref()
    }

    pub fn set_models(&mut self, models: ModelTable) {
        self.models = Arc::new(models);
    }

    pub fn models(&self) -> &Arc<ModelTable> {
        &self.models
    }

    pub fn set_road_kinds(&mut self, road_kinds: RoadKindTable) {
        self.road_kinds = Arc::new(road_kinds);
    }

    pub fn road_kinds(&self) -> &Arc<RoadKindTable> {
        &self.road_kinds
    }

    pub fn set_stamps(&mut self, stamps: StampTable) {
        self.stamps = stamps;
    }

    pub fn stamps(&self) -> &StampTable {
        &self.stamps
    }

    pub fn set_cloud_misfits(&mut self, misfits: Vec<Option<CloudMisfit>>) {
        self.cloud_misfits = misfits;
    }

    pub fn cloud_misfit(&self, image: ImageId) -> Option<CloudMisfit> {
        self.cloud_misfits.get(image).copied().flatten()
    }

    pub fn resolve(&self, name: &str) -> Option<PropertyId> {
        self.by_name.get(name).copied()
    }

    pub fn def(&self, id: PropertyId) -> &PropertyDef {
        &self.defs[id as usize]
    }

    pub fn name(&self, id: PropertyId) -> &str {
        &self.defs[id as usize].name
    }

    pub fn kind(&self, id: PropertyId) -> PropKind {
        self.defs[id as usize].kind
    }

    pub fn len(&self) -> usize {
        self.defs.len()
    }

    pub fn is_empty(&self) -> bool {
        self.defs.is_empty()
    }

    pub fn iter(&self) -> impl Iterator<Item = (PropertyId, &PropertyDef)> {
        self.defs
            .iter()
            .enumerate()
            .map(|(i, def)| (i as PropertyId, def))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn builtins_get_fixed_ids() {
        let table = PropertyTable::new();
        assert_eq!(table.resolve("position"), Some(POSITION));
        assert_eq!(table.resolve("velocity"), Some(VELOCITY));
        assert_eq!(table.kind(COLLIDES), PropKind::Flag);
        assert_eq!(table.resolve("image"), Some(IMAGE));
        assert_eq!(table.kind(IMAGE), PropKind::Image);
        assert_eq!(table.resolve("opacity"), Some(OPACITY));
        assert_eq!(table.kind(OPACITY), PropKind::Number);
        assert_eq!(table.resolve("flip_x"), Some(FLIP_X));
        assert_eq!(table.kind(FLIP_X), PropKind::Flag);
        assert_eq!(table.resolve("shape"), Some(SHAPE));
        assert_eq!(table.kind(SHAPE), PropKind::Shape);
        assert_eq!(table.resolve("height"), Some(HEIGHT));
        assert_eq!(table.kind(HEIGHT), PropKind::Number);
        assert_eq!(table.resolve("deck"), Some(DECK));
        assert_eq!(table.kind(DECK), PropKind::Flag);
        assert_eq!(table.resolve("parallax"), Some(PARALLAX));
        assert_eq!(table.kind(PARALLAX), PropKind::Number);
        assert_eq!(table.resolve("repeat_x"), Some(REPEAT_X));
        assert_eq!(table.kind(REPEAT_X), PropKind::Flag);
        assert_eq!(table.resolve("sway"), Some(SWAY));
        assert_eq!(table.kind(SWAY), PropKind::Number);
        for (name, id, kind) in [
            ("smoke", SMOKE, PropKind::Number),
            ("smoke_height", SMOKE_HEIGHT, PropKind::Number),
            ("smoke_color", SMOKE_COLOR, PropKind::Color),
            ("sparks", SPARKS, PropKind::Number),
            ("sparks_reach", SPARKS_REACH, PropKind::Number),
            ("sparks_direction", SPARKS_DIRECTION, PropKind::Number),
            ("sparks_spread", SPARKS_SPREAD, PropKind::Number),
            ("leaf_fall", LEAF_FALL, PropKind::Number),
            ("leaf_color", LEAF_COLOR, PropKind::Color),
            ("fluff", FLUFF, PropKind::Number),
            ("fluff_color", FLUFF_COLOR, PropKind::Color),
            ("butterflies", BUTTERFLIES, PropKind::Number),
            ("butterfly_color", BUTTERFLY_COLOR, PropKind::Color),
        ] {
            assert_eq!(table.resolve(name), Some(id), "{name}");
            assert_eq!(table.kind(id), kind, "{name}");
            assert!(PARTICLE_PROPERTIES.contains(&id), "{name}");
        }
        for (name, id, kind) in [
            ("clouds", CLOUDS, PropKind::Number),
            ("cloud_images", CLOUD_IMAGES, PropKind::ImageList),
        ] {
            assert_eq!(table.resolve(name), Some(id), "{name}");
            assert_eq!(table.kind(id), kind, "{name}");
            assert!(CLOUD_PROPERTIES.contains(&id), "{name}");
            assert!(!PARTICLE_PROPERTIES.contains(&id), "{name}");
        }
        for (name, id, kind) in [
            ("fire", FIRE, PropKind::Number),
            ("fire_color", FIRE_COLOR, PropKind::Color),
            ("fire_glow", FIRE_GLOW, PropKind::Number),
            ("fire_coals", FIRE_COALS, PropKind::Number),
            ("fire_smolder", FIRE_SMOLDER, PropKind::Number),
        ] {
            assert_eq!(table.resolve(name), Some(id), "{name}");
            assert_eq!(table.kind(id), kind, "{name}");
            assert!(FIRE_PROPERTIES.contains(&id), "{name}");
            assert!(!PARTICLE_PROPERTIES.contains(&id), "{name}");
            assert!(!CLOUD_PROPERTIES.contains(&id), "{name}");
        }
        for (name, id, kind) in [
            ("run_speed", RUN_SPEED, PropKind::Number),
            ("jump_height", JUMP_HEIGHT, PropKind::Number),
            ("jump_time", JUMP_TIME, PropKind::Number),
            ("hold_left", HOLD_LEFT, PropKind::Flag),
            ("hold_right", HOLD_RIGHT, PropKind::Flag),
            ("hold_jump", HOLD_JUMP, PropKind::Flag),
            ("on_ground", ON_GROUND, PropKind::Flag),
            ("road", ROAD, PropKind::Flag),
            ("road_speed", ROAD_SPEED, PropKind::Number),
            ("drive_to", DRIVE_TO, PropKind::Vec2),
            ("drive_speed", DRIVE_SPEED, PropKind::Number),
        ] {
            assert_eq!(table.resolve(name), Some(id), "{name}");
            assert_eq!(table.kind(id), kind, "{name}");
        }
        assert_eq!(table.resolve("time_scale"), Some(TIME_SCALE));
        assert_eq!(table.kind(TIME_SCALE), PropKind::Number);
        assert_eq!(table.resolve("road_kind"), Some(ROAD_KIND));
        assert_eq!(table.kind(ROAD_KIND), PropKind::Text);
        assert_eq!(table.resolve("bend"), Some(BEND));
        assert_eq!(table.kind(BEND), PropKind::Number);
        assert_eq!(table.resolve("facing"), Some(FACING));
        assert_eq!(table.kind(FACING), PropKind::Rotation);
        assert_eq!(table.resolve("animation"), Some(ANIMATION));
        assert_eq!(table.kind(ANIMATION), PropKind::Text);
        for (name, id, kind) in [
            ("climb", CLIMB, PropKind::Flag),
            ("climbing", CLIMBING, PropKind::Flag),
            ("climb_speed", CLIMB_SPEED, PropKind::Number),
            ("hold", HOLD, PropKind::Hold),
            ("outfit", OUTFIT, PropKind::Outfit),
        ] {
            assert_eq!(table.resolve(name), Some(id), "{name}");
            assert_eq!(table.kind(id), kind, "{name}");
        }
        assert_eq!(table.resolve("particles"), None);
    }

    #[test]
    fn a_table_is_flat_until_the_scene_says_otherwise() {
        let mut table = PropertyTable::new();
        assert!(!table.three_d());
        table.set_three_d(true);
        assert!(table.three_d());
    }

    #[test]
    fn author_property_cannot_shadow_image_or_opacity() {
        let mut table = PropertyTable::new();
        assert_eq!(table.declare_author("image", PropKind::Flag), Err(IMAGE));
        assert_eq!(
            table.declare_author("opacity", PropKind::Flag),
            Err(OPACITY)
        );
    }

    #[test]
    fn author_property_cannot_shadow_builtin() {
        let mut table = PropertyTable::new();
        let result = table.declare_author("position", PropKind::Number);
        assert_eq!(result, Err(POSITION));
    }

    #[test]
    fn author_property_gets_new_id() {
        let mut table = PropertyTable::new();
        let id = table.declare_author("score", PropKind::Number).unwrap();
        assert_eq!(table.resolve("score"), Some(id));
        assert_eq!(table.kind(id), PropKind::Number);
    }
}
