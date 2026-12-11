pub mod atlas;
pub mod clouds;
pub mod fire;
pub mod materials;
pub mod models;
mod particle_shapes;
pub mod particles;
pub mod relief;
pub mod scene3d;
pub mod text_area;
pub mod video_play;
pub mod water_map;
pub mod wind;

#[cfg(target_arch = "wasm32")]
mod gpu;
#[cfg(target_arch = "wasm32")]
mod gpu3d;
#[cfg(target_arch = "wasm32")]
mod gpu_models;
#[cfg(target_arch = "wasm32")]
mod video;
#[cfg(target_arch = "wasm32")]
pub use gpu::{
    DrawRect, GpuBackend, Renderer, TextDraw, UiBatch, UiLayers, WorldOverlay, WorldRun,
    WorldTextDraw,
};
#[cfg(target_arch = "wasm32")]
pub use gpu_models::ModelsFrame;
#[cfg(target_arch = "wasm32")]
pub use gpu3d::{Globals3d, GroundVertex, Scene3dFrame, ShapeInstance};
#[cfg(target_arch = "wasm32")]
pub use video::{PanelInput, PanelPlay, VideoRole, VideoSource};
