use super::{Hold, Layout, Map, Position, Workload};
use serde::Serialize;

#[path = "effort.rs"]
pub(crate) mod effort;
#[path = "optimize.rs"]
pub(crate) mod optimize;

#[derive(Default, Serialize)]
pub(super) struct Report {
    #[serde(skip)]
    pub(super) presses: Map<String, u64>,
    #[serde(skip)]
    pub(super) layers: Map<String, u64>,
    outputs: u64,
    covered: u64,
    unsupported: Map<String, u64>,
    pairs: u64,
    covered_pairs: u64,
    layer_holds: u64,
    #[serde(skip_serializing_if = "Option::is_none")]
    shift: Option<ShiftCounts>,
    finger_presses: Map<String, u64>,
    same_finger_moves: u64,
    same_finger_travel_u: f64,
}

#[derive(Clone, Copy)]
struct Route<'a> {
    key: &'a Position,
    trigger: Option<&'a Position>,
}

// Layout validation guarantees one trigger per layer and resolved position IDs.
fn routes(layout: &Layout) -> Map<&str, Route<'_>> {
    let mut routes = Map::new();
    let mut positions = Map::new();
    for key in &layout.positions {
        positions.insert(&key.id, key);
        if let Some(token) = &key.tap {
            routes
                .entry(token.as_str())
                .or_insert(Route { key, trigger: None });
        }
    }
    for trigger in &layout.positions {
        if let Some(Hold::Layer(layer)) = &trigger.hold {
            for (id, token) in &layout.layers[layer] {
                let key = positions[id];
                if key.finger != trigger.finger {
                    routes.entry(token.as_str()).or_insert(Route {
                        key,
                        trigger: Some(trigger),
                    });
                }
            }
        }
    }
    routes
}

#[derive(Default, Serialize)]
struct ShiftCounts {
    outputs: u64,
    holds: u64,
}

// Only infer a two-key US chord. Layered keys would need a third press and
// verification of the active modifiers on that layer, which v1 cannot express.
fn shift_routes<'a>(layout: &'a Layout, work: &'a Workload, routes: &mut Map<&'a str, Route<'a>>) {
    const PLAIN: &str = "abcdefghijklmnopqrstuvwxyz`1234567890-=[]\\;',./";
    const SHIFTED: &str = "ABCDEFGHIJKLMNOPQRSTUVWXYZ~!@#$%^&*()_+{}|:\"<>?";
    let shifts:Vec<_>=layout.positions.iter().filter(|p|matches!(&p.hold,Some(Hold::Modifier(m)) if matches!(m.as_str(),"LSHFT"|"RSHFT"|"LSHIFT"|"RSHIFT"|"Shift"))).collect();
    for token in work.counts.keys() {
        if routes.contains_key(token.as_str()) || token.len() != 1 {
            continue;
        }
        let Some(index) = SHIFTED.find(token) else {
            continue;
        };
        let plain = &PLAIN[index..index + 1];
        let best = layout
            .positions
            .iter()
            .filter(|key| key.tap.as_deref() == Some(plain))
            .flat_map(|key| shifts.iter().map(move |&modifier| (key, modifier)))
            .filter(|(key, modifier)| key.finger != modifier.finger)
            .min_by_key(|(key, modifier)| {
                key.finger.as_bytes()[0] == modifier.finger.as_bytes()[0]
            });
        if let Some((key, modifier)) = best {
            routes.insert(
                token,
                Route {
                    key,
                    trigger: Some(modifier),
                },
            );
        }
    }
}

pub(super) fn score(layout: &Layout, work: &Workload, shift: bool) -> Report {
    let mut routes = routes(layout);
    let mut r = Report::default();
    if shift {
        shift_routes(layout, work, &mut routes);
        r.shift = Some(ShiftCounts::default());
    }
    // Consecutive outputs using the same physical trigger can share a hold.
    let mut holds = Map::new();
    for (token, &count) in &work.counts {
        let n = u64::from(count);
        r.outputs += n;
        let Some(route) = routes.get(token.as_str()) else {
            r.unsupported.insert(token.clone(), n);
            continue;
        };
        r.covered += n;
        *r.presses.entry(route.key.id.clone()).or_default() += n;
        *r.finger_presses
            .entry(route.key.finger.clone())
            .or_default() += n;
        if let Some(t) = route.trigger {
            if let (Some(counts), Some(Hold::Modifier(_))) = (&mut r.shift, &t.hold) {
                counts.outputs += n;
            }
            *holds.entry(&t.id).or_insert(0u64) += n;
        }
    }
    for (a, b, n) in &work.pairs {
        let n = u64::from(*n);
        r.pairs += n;
        let (Some(from), Some(to)) = (routes.get(a.as_str()), routes.get(b.as_str())) else {
            continue;
        };
        r.covered_pairs += n;
        if let (Some(t), Some(u)) = (from.trigger, to.trigger) {
            if t.id == u.id {
                *holds.get_mut(&t.id).expect("counted layer") -= n;
            }
        }
        let (p, q) = (from.key, to.key);
        if p.finger == q.finger && p.id != q.id {
            r.same_finger_moves += n;
            // Finite input coordinates can still overflow on subtraction.
            let movement = (p.x - q.x).hypot(p.y - q.y) * n as f64;
            r.same_finger_travel_u = (r.same_finger_travel_u + movement).min(f64::MAX);
        }
    }
    for trigger in &layout.positions {
        let Some(&n) = holds.get(&trigger.id) else {
            continue;
        };
        match &trigger.hold {
            Some(Hold::Layer(layer)) => {
                r.layers.insert(layer.clone(), n);
                r.layer_holds += n;
            }
            Some(Hold::Modifier(_)) => r.shift.as_mut().expect("shift route enabled").holds += n,
            None => unreachable!("validated route trigger"),
        }
        *r.presses.entry(trigger.id.clone()).or_default() += n;
        let finger = &trigger.finger;
        *r.finger_presses.entry(finger.clone()).or_default() += n;
    }
    r
}

#[path = "dashboard.rs"]
pub(super) mod dashboard;

#[cfg(test)]
mod tests {
    use super::*;
    fn fixture(name: &str) -> Layout {
        let l: Layout = serde_json::from_str(name).unwrap();
        l.validate().unwrap();
        l
    }
    const MINI: &str = include_str!("../../../examples/mini.json");
    const TORN: &str = include_str!("../../../examples/tornblue.json");
    #[test]
    fn hand_calculated_comparison() {
        let w: Workload =
            serde_json::from_str(include_str!("../../../examples/workload.json")).unwrap();
        w.validate().unwrap();
        let small = score(&fixture(MINI), &w, false);
        let split = score(&fixture(TORN), &w, false);
        for r in [&small, &split] {
            assert_eq!(
                (r.covered, r.outputs, r.covered_pairs, r.pairs),
                (5, 6, 4, 5)
            );
            assert_eq!(r.unsupported["λ"], 1);
            assert_eq!(r.finger_presses.values().sum::<u64>(), 5 + r.layer_holds);
        }
        assert_eq!((small.layer_holds, split.layer_holds), (1, 2));
        assert_eq!(
            (small.same_finger_moves, small.same_finger_travel_u),
            (1, 1.0)
        );
        assert_eq!(small.finger_presses["LI"], 4);
        assert_eq!(split.same_finger_moves, 1);
        assert!((split.same_finger_travel_u - 1.0_f64.hypot(1.125)).abs() < 1e-9);
    }
    #[test]
    fn share_one_hold_per_run() {
        let w: Workload =
            serde_json::from_str(r#"{"version":1,"counts":{";":4},"pairs":[[";",";",2]]}"#)
                .unwrap();
        w.validate().unwrap();
        let mut l = fixture(MINI);
        let r = score(&l, &w, false);
        assert_eq!(
            (r.layer_holds, r.finger_presses["RT"], r.same_finger_moves),
            (2, 2, 0)
        );
        l.positions[0].finger = "RT".into();
        assert_eq!(score(&l, &w, false).covered, 0);
        l.positions[1].tap = Some(";".into());
        assert_eq!(score(&l, &w, false).layer_holds, 0);
        assert_eq!(score(&l, &w, false).covered, 4);
    }

    #[test]
    fn shifted_runs_charge_the_opposite_hand_and_break_at_hand_changes() {
        let w:Workload=serde_json::from_str(r#"{"version":1,"counts":{"A":1,"F":1,"J":1,"?":1},"pairs":[["A","F",1],["F","J",1],["J","?",1]]}"#).unwrap();
        w.validate().unwrap();
        let layout = fixture(TORN);
        assert_eq!(score(&layout, &w, false).covered, 0);
        let report = score(&layout, &w, true);
        assert_eq!(
            (report.covered, report.covered_pairs, report.layer_holds),
            (4, 3, 0)
        );
        let counts = report.shift.unwrap();
        assert_eq!((counts.outputs, counts.holds), (4, 2));
        assert_eq!(report.presses["p16"], 2);
        assert_eq!(report.presses["p19"], 2);
        assert_eq!(report.finger_presses.values().sum::<u64>(), 6);
    }

    #[test]
    fn no_self_chording_or_inferred_three_key_routes() {
        let w: Workload = serde_json::from_str(
            r#"{"version":1,"counts":{"A":1,"B":1,"(":1,"_":1,"?":1},"pairs":[]}"#,
        )
        .unwrap();
        let mut mini = fixture(MINI);
        let r = score(&mini, &w, true);
        assert_eq!(r.covered, 0);
        mini.positions[0].finger = "LP".into();
        assert_eq!(score(&mini, &w, true).covered, 1);
        let mut split = fixture(TORN);
        split
            .layers
            .get_mut("SYM")
            .unwrap()
            .insert("p13".into(), "?".into());
        let r = score(&split, &w, true);
        assert_eq!(
            (r.covered, r.layer_holds, r.shift.unwrap().holds),
            (4, 2, 2)
        );
        assert_eq!(r.unsupported["_"], 1);
    }
}
