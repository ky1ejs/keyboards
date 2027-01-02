//! Explicit preferences applied to an existing route report. No rerouting.
use super::{Layout, Map, Report};
use serde::{Deserialize, Serialize};

#[derive(Deserialize)]
#[serde(default, deny_unknown_fields)]
pub(crate) struct Weights {
    finger: Map<String, f64>,
    reach: Map<String, f64>,
    thumb: f64,
    imbalance: f64,
    travel: f64,
    hold: f64,
}

impl Default for Weights {
    fn default() -> Self {
        Self {
            finger: Map::new(),
            reach: Map::new(),
            thumb: 0.0,
            imbalance: 0.0,
            travel: 1.0,
            hold: 0.0,
        }
    }
}

impl Weights {
    pub(crate) fn validate(&self) -> crate::Result<()> {
        for key in self.finger.keys() {
            if !matches!(
                key.as_str(),
                "LP" | "LR" | "LM" | "LI" | "LT" | "RT" | "RI" | "RM" | "RR" | "RP"
            ) {
                return Err(format!("unknown finger {key:?}"));
            }
        }
        if self.reach.contains_key("") {
            return Err("reach costs require a nonempty position ID".into());
        }
        let scalars = [self.thumb, self.imbalance, self.travel, self.hold];
        if scalars
            .iter()
            .chain(self.finger.values())
            .chain(self.reach.values())
            .any(|x| !(0.0..=1_000_000.0).contains(x))
        {
            return Err("each effort weight must be finite and between 0 and 1000000".into());
        }
        Ok(())
    }
}

#[derive(Serialize)]
pub(crate) struct Estimate {
    left_presses: u64,
    right_presses: u64,
    thumb_presses: u64,
    unused_reach_ids: Vec<String>,
    finger: f64,
    reach: f64,
    thumb: f64,
    imbalance: f64,
    travel: f64,
    hold: f64,
    pub total: f64,
}

pub(crate) fn evaluate(layout: &Layout, report: &Report, weights: &Weights) -> Estimate {
    let (mut left, mut right, mut thumbs) = (0u64, 0u64, 0u64);
    let mut finger = 0.0;
    for (code, &n) in &report.finger_presses {
        if code.starts_with('L') {
            left += n;
        } else {
            right += n;
        }
        if code.ends_with('T') {
            thumbs += n;
        }
        finger += weights.finger.get(code).copied().unwrap_or(1.0) * n as f64;
    }

    let mut reach = 0.0;
    let mut unused_reach_ids = Vec::new();
    for (id, &cost) in &weights.reach {
        if layout.positions.iter().any(|position| position.id == *id) {
            reach += cost * report.presses.get(id).copied().unwrap_or(0) as f64;
        } else {
            unused_reach_ids.push(id.clone());
        }
    }
    let thumb = weights.thumb * thumbs as f64;
    let imbalance = weights.imbalance * left.abs_diff(right) as f64;
    let travel = (weights.travel * report.same_finger_travel_u).min(f64::MAX);
    let hold = weights.hold * report.layer_holds as f64;
    let total = (finger + reach + thumb + imbalance + travel + hold).min(f64::MAX);
    Estimate {
        left_presses: left,
        right_presses: right,
        thumb_presses: thumbs,
        unused_reach_ids,
        finger,
        reach,
        thumb,
        imbalance,
        travel,
        hold,
        total,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::Workload;

    fn fixture(source: &str) -> (Layout, Report) {
        let layout: Layout = serde_json::from_str(source).unwrap();
        let workload: Workload =
            serde_json::from_str(include_str!("../../../examples/workload.json")).unwrap();
        let report = super::super::score(&layout, &workload, false);
        (layout, report)
    }

    const MINI: &str = include_str!("../../../examples/mini.json");

    #[test]
    fn hand_calculated_components() {
        let (layout, report) = fixture(MINI);
        let weights: Weights = serde_json::from_str(
            r#"{
            "finger":{"LI":2},"reach":{"home":3,"thumb":2,"missing":1},
            "thumb":4,"imbalance":5,"travel":6,"hold":7
        }"#,
        )
        .unwrap();
        weights.validate().unwrap();
        let cost = evaluate(&layout, &report, &weights);
        assert_eq!(
            (cost.left_presses, cost.right_presses, cost.thumb_presses),
            (4, 2, 1)
        );
        assert_eq!(cost.unused_reach_ids, ["missing"]);
        assert_eq!((cost.finger, cost.reach, cost.thumb), (10.0, 11.0, 4.0));
        assert_eq!((cost.imbalance, cost.travel, cost.hold), (10.0, 6.0, 7.0));
        assert_eq!(cost.total, 48.0);
    }

    #[test]
    fn sensitivity_to_left_index_load() {
        let normal: Weights = serde_json::from_str("{}").unwrap();
        let weighted: Weights =
            serde_json::from_str(include_str!("../../../examples/weights.json")).unwrap();
        weighted.validate().unwrap();
        let (mini, a) = fixture(MINI);
        let (split, b) = fixture(include_str!("../../../examples/tornblue.json"));
        assert_eq!(a.unsupported, b.unsupported);
        assert_eq!(evaluate(&mini, &a, &normal).total, 7.0);
        assert_eq!(evaluate(&mini, &a, &weighted).total, 11.0);
        let distance = 1.0_f64.hypot(1.125);
        assert!((evaluate(&split, &b, &normal).total - 7.0 - distance).abs() < 1e-9);
        assert!((evaluate(&split, &b, &weighted).total - 9.0 - distance).abs() < 1e-9);
    }

    #[test]
    fn invalid_preferences() {
        for input in [
            r#"{"finger":{"index":1}}"#,
            r#"{"reach":{"home":-1}}"#,
            r#"{"thumb":1000001}"#,
            r#"{"reach":{"":1}}"#,
        ] {
            assert!(
                serde_json::from_str::<Weights>(input)
                    .unwrap()
                    .validate()
                    .is_err()
            );
        }
        assert!(serde_json::from_str::<Weights>(r#"{"typo":4}"#).is_err());
    }

    #[test]
    fn extreme_distances_remain_finite() {
        let (mut layout, _) = fixture(MINI);
        layout.positions[0].x = f64::MAX;
        layout.positions[1].x = -f64::MAX;
        let work: Workload =
            serde_json::from_str(include_str!("../../../examples/workload.json")).unwrap();
        let report = super::super::score(&layout, &work, false);
        assert_eq!(report.same_finger_travel_u, f64::MAX);
        let w = Weights {
            travel: 2.0,
            ..Weights::default()
        };
        let cost = evaluate(&layout, &report, &w);
        assert_eq!(cost.total, f64::MAX);
        assert_eq!(cost.travel, f64::MAX);
    }
}
