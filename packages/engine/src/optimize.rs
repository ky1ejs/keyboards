//! Exhaustive one-edit search over explicitly approved symbol bindings.
use super::effort::{Weights, evaluate};
use super::{Report, score};
use crate::{Hold, Layout, Map, Result, Set, Workload};
use serde::{Deserialize, Serialize};

type Slot = (String, String);

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Constraints {
    version: u8,
    movable: Vec<Slot>,
    #[serde(default)]
    free: Vec<Slot>,
    #[serde(default)]
    locked: Vec<Slot>,
}

impl Constraints {
    fn slots(&self, layout: &Layout) -> Result<(Vec<Slot>, Vec<Slot>)> {
        if self.version != 1 || self.movable.len() + self.free.len() > 64 {
            return Err("expected v1 constraints with at most 64 candidate slots".into());
        }
        let mut seen = Set::new();
        for (group, slots) in [
            ("movable", &self.movable),
            ("free", &self.free),
            ("locked", &self.locked),
        ] {
            for slot @ (layer, id) in slots {
                // A lock may overlap an approved slot. All other repeats are mistakes.
                if !seen.insert((group == "locked", slot)) {
                    return Err(format!("repeated slot {layer}/{id}"));
                }
                let Some(key) = layout.positions.iter().find(|key| key.id == *id) else {
                    return Err(format!("unknown position {id}"));
                };
                if !matches!(layer.as_str(), "SYM" | "SYM2") || !layout.layers.contains_key(layer) {
                    return Err(format!("unknown or forbidden symbol layer {layer}"));
                }
                if group == "locked" {
                    continue;
                }
                let trigger = layout
                    .positions
                    .iter()
                    .find(|p| matches!(&p.hold, Some(Hold::Layer(l)) if l == layer))
                    .ok_or_else(|| format!("missing trigger for {layer}"))?;
                if trigger.finger.starts_with(&key.finger[..1]) {
                    return Err(format!("{layer}/{id} must be opposite its layer trigger"));
                }
                match (group, layout.layers[layer].get(id)) {
                    ("movable", Some(token))
                        if token.len() == 1 && token.as_bytes()[0].is_ascii_punctuation() => {}
                    ("free", None) => {}
                    _ => return Err(format!("invalid {group} declaration for {layer}/{id}")),
                }
            }
        }
        let unlocked = |slots: &[Slot]| {
            let mut approved: Vec<_> = slots
                .iter()
                .filter(|s| !self.locked.contains(s))
                .cloned()
                .collect();
            approved.sort();
            approved
        };
        Ok((unlocked(&self.movable), unlocked(&self.free)))
    }
}

#[derive(Serialize)]
struct Metrics {
    total: f64,
    layer_holds: u64,
    #[serde(skip_serializing_if = "Option::is_none")]
    shift: Option<super::ShiftCounts>,
    same_finger_moves: u64,
    same_finger_travel_u: f64,
    finger_presses: Map<String, u64>,
}

fn metrics(layout: &Layout, report: Report, weights: &Weights) -> Result<Metrics> {
    let total = evaluate(layout, &report, weights).total;
    if !total.is_finite() || total == f64::MAX || report.same_finger_travel_u == f64::MAX {
        return Err("non-finite estimate".into());
    }
    Ok(Metrics {
        total,
        layer_holds: report.layer_holds,
        shift: report.shift,
        same_finger_moves: report.same_finger_moves,
        same_finger_travel_u: report.same_finger_travel_u,
        finger_presses: report.finger_presses,
    })
}

#[derive(Serialize)]
struct Candidate {
    operation: &'static str,
    from: Slot,
    to: Slot,
    token: String,
    exchange: Option<String>,
    delta: f64,
    #[serde(flatten)]
    metrics: Metrics,
}

#[derive(Serialize)]
struct Ranking {
    outputs: u64,
    covered: u64,
    pairs: u64,
    covered_pairs: u64,
    baseline: Metrics,
    candidates: Vec<Candidate>,
}

pub(crate) fn rank(
    layout: &Layout,
    work: &Workload,
    weights: &Weights,
    constraints: &Constraints,
    shift: bool,
) -> Result<impl Serialize> {
    let (movable, free) = constraints.slots(layout)?;
    let base = score(layout, work, shift);
    let unsupported = base.unsupported.clone();
    let mut ranking = Ranking {
        outputs: base.outputs,
        covered: base.covered,
        pairs: base.pairs,
        covered_pairs: base.covered_pairs,
        baseline: metrics(layout, base, weights)?,
        candidates: Vec::new(),
    };
    for (index, from) in movable.iter().enumerate() {
        let token = &layout.layers[&from.0][&from.1];
        for to in movable[index + 1..].iter().chain(&free) {
            let exchange = layout.layers[&to.0].get(&to.1);
            if exchange == Some(token) {
                continue;
            }
            let mut next = layout.clone();
            next.layers
                .get_mut(&to.0)
                .unwrap()
                .insert(to.1.clone(), token.clone());
            if let Some(other) = exchange {
                next.layers
                    .get_mut(&from.0)
                    .unwrap()
                    .insert(from.1.clone(), other.clone());
            }
            let report = score(&next, work, shift);
            if report.unsupported != unsupported || report.covered_pairs != ranking.covered_pairs {
                continue;
            }
            let metrics = metrics(&next, report, weights)?;
            ranking.candidates.push(Candidate {
                operation: if exchange.is_some() { "swap" } else { "copy" },
                from: from.clone(),
                to: to.clone(),
                token: token.clone(),
                exchange: exchange.cloned(),
                delta: metrics.total - ranking.baseline.total,
                metrics,
            });
        }
    }
    // Stable sort preserves the canonical slot order on ties.
    ranking
        .candidates
        .sort_by(|a, b| a.metrics.total.total_cmp(&b.metrics.total));
    Ok(ranking)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn inputs() -> (Layout, Workload, Constraints) {
        let layout: Layout =
            serde_json::from_str(include_str!("../../../examples/tornblue.json")).unwrap();
        let work: Workload =
            serde_json::from_str(include_str!("../../../examples/workload.json")).unwrap();
        let constraints =
            serde_json::from_str(include_str!("../../../examples/constraints.json")).unwrap();
        layout.validate().unwrap();
        work.validate().unwrap();
        (layout, work, constraints)
    }

    #[test]
    fn one_edit_tradeoffs_and_locks() {
        let (layout, work, mut rules) = inputs();
        let weights = Weights::default();
        let run = |c: &Constraints| {
            serde_json::to_value(rank(&layout, &work, &weights, c, false).unwrap()).unwrap()
        };
        let result = run(&rules);
        assert_eq!(result["covered"], 5);
        assert_eq!(result["baseline"]["layer_holds"], 2);
        let rows = result["candidates"].as_array().unwrap();
        assert_eq!(rows.len(), 5);
        assert!(
            rows.windows(2)
                .all(|p| p[0]["total"].as_f64() <= p[1]["total"].as_f64())
        );
        assert!(!result.to_string().contains("p16"));
        assert_eq!(rows.iter().filter(|c| c["operation"] == "swap").count(), 1);
        let copy = rows
            .iter()
            .find(|c| c["token"] == ";" && c["to"][1] == "p13")
            .unwrap();
        assert_eq!(copy["layer_holds"], 1);
        assert_eq!(copy["finger_presses"]["LP"], 3);
        assert_eq!(
            copy["delta"].as_f64().unwrap(),
            copy["total"].as_f64().unwrap() - result["baseline"]["total"].as_f64().unwrap()
        );
        rules.movable.reverse();
        rules.free.reverse();
        assert_eq!(result, run(&rules));
        rules.free.clear();
        assert_eq!(run(&rules)["candidates"].as_array().unwrap().len(), 1);
        assert!(!layout.layers["SYM"].contains_key("p13"));
    }

    #[test]
    fn rejects_ambiguous_or_unsafe_slots() {
        let (mut layout, _, mut rules) = inputs();
        for (layer, id) in [
            ("NAV", "p13"),
            ("SYM", "p1"),
            ("SYM", "p20"),
            ("SYM", "p41"),
            ("SYM", "missing"),
        ] {
            rules.free = vec![(layer.into(), id.into())];
            assert!(rules.slots(&layout).is_err());
        }
        rules.free.clear();
        rules.movable.push(rules.movable[0].clone());
        assert!(rules.slots(&layout).is_err());
        rules.movable.pop();
        layout
            .layers
            .get_mut("SYM")
            .unwrap()
            .insert("p29".into(), "x".into());
        assert!(rules.slots(&layout).is_err());
    }
}
