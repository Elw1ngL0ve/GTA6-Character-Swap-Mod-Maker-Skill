//! Single-player VIper starter using the SDK's native multi-component route.
//! No Classic-specific slot assumptions, wardrobe edits or deformation tables.
#![no_std]
extern crate alloc;
mod target;

use alloc::{format, rc::Rc, vec::Vec};
use core::cell::RefCell;
use viper::{Flow, Game, Key, Mod};
use viper::glb::{CoordSystem, GlbAsset};
use viper::native_mesh::{self, NativePedMeshSwap};
use viper_rt::sys::{self, WidePath};

viper::register!(register);

type Owner = (usize, u32, usize, usize);

fn local_file(name: &str, limit: usize) -> Option<Vec<u8>> {
    let path: Vec<u16> = viper::replace::resolve_glb_path(name).encode_utf16().collect();
    let data = sys::read_file(&WidePath::join(&[&path], ""), limit + 1)?;
    (data.len() <= limit).then_some(data)
}

fn load(g: &Game<'_>, expected: Owner) -> Option<NativePedMeshSwap> {
    let bytes = local_file(target::GEOMETRY, 32 * 1024 * 1024)?;
    let asset = GlbAsset::from_bytes_with_coords(&bytes, CoordSystem::GltfYUp).ok()?;
    if !asset.has_skin_weights() || asset.indices.is_empty() { return None; }
    let raw = local_file(target::ALBEDO, 8 + 4096 * 4096 * 4)?;
    let w = u32::from_le_bytes(raw.get(0..4)?.try_into().ok()?);
    let h = u32::from_le_bytes(raw.get(4..8)?.try_into().ok()?);
    if !(1..=4096).contains(&w) || !(1..=4096).contains(&h)
        || raw.len() != 8 + (w * h * 4) as usize { return None; }
    let ped = g.player().ok()?;
    if g.cutscene_active() || !ped.is_alive() || ped.model().ok()?.hash() != target::MODEL
        || (ped.entity().address(), ped.entity().slot(), native_mesh::ped_draw_handler(&ped),
            native_mesh::ped_skeleton(&ped)) != expected { return None; }
    let label = format!("av_{:x}", sys::now_ms());
    NativePedMeshSwap::install_multi(g, &ped, &asset, &label, Some((w, h, &raw[8..])))
}

#[derive(Default)]
struct State {
    enabled: bool,
    owner: Option<Owner>,
    first_seen: u64,
    failed: bool,
    swap: Option<NativePedMeshSwap>,
}

impl State {
    fn clear(&mut self, g: &Game<'_>) {
        if let Some(mut swap) = self.swap.take() {
            swap.restore(g);
            viper::log!("AVATAR restored {}", target::LABEL);
        }
        self.owner = None;
        self.failed = false;
    }

    fn tick(&mut self, g: &Game<'_>) {
        if !self.enabled { return; }
        let candidate = g.player().ok().and_then(|ped| {
            if g.cutscene_active() || !ped.is_alive() || ped.model().ok()?.hash() != target::MODEL {
                return None;
            }
            let draw = native_mesh::ped_draw_handler(&ped);
            let rig = native_mesh::ped_skeleton(&ped);
            (draw != 0 && rig != 0).then(|| (ped.entity().address(), ped.entity().slot(), draw, rig))
        });
        let now = sys::now_ms();
        if candidate != self.owner {
            self.clear(g);
            self.owner = candidate;
            self.first_seen = now;
            if candidate.is_some() { viper::log!("AVATAR owner {}", target::LABEL); }
            return;
        }
        let Some(id) = candidate else { return; };
        if self.failed || now.saturating_sub(self.first_seen) < 750 { return; }
        if let Some(active) = &mut self.swap {
            if active.is_live() {
                active.tick_texture(g);
                if active.texture_status() != Some(false) { return; }
            }
            self.clear(g);
            self.owner = Some(id);
            self.failed = true;
            viper::log!("AVATAR stale or texture refused. Insert to retry.");
            return;
        }
        self.swap = load(g, id);
        self.failed = self.swap.is_none();
        if self.failed {
            viper::log!("AVATAR refused {}. Check GLB, TEX, rig and component capacity. Insert to retry.", target::LABEL);
        } else {
            viper::log!("AVATAR geometry installed {}. Texture pending.", target::LABEL);
        }
    }
}

fn register(m: &mut Mod) {
    let state = Rc::new(RefCell::new(State { enabled: true, ..State::default() }));
    for (name, key, enable) in [("apply", Key::Insert, true), ("restore", Key::Delete, false)] {
        let s = state.clone();
        m.action(name, key, move |g| {
            let mut st = s.borrow_mut();
            st.clear(g);
            st.enabled = enable;
            Ok(())
        });
    }
    let s = state.clone();
    m.on_start(move |g| {
        viper::log!("AVATAR ready {}", target::LABEL);
        let tick = s.clone();
        g.every(100, move |g| {
            tick.borrow_mut().tick(g);
            Ok(Flow::Continue)
        });
        Ok(())
    });
    m.on_unload(move |g| {
        state.borrow_mut().clear(g);
        Ok(())
    });
}
