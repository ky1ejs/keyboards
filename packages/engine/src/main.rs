mod score;
use serde::Deserialize;
use std::{
    collections::{BTreeMap as Map, BTreeSet as Set},
    env, fs,
};

type Result<T> = std::result::Result<T, String>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Workload {
    version: u8,
    counts: Map<String, u32>,
    pairs: Vec<(String, String, u32)>,
}

#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
struct Layout {
    version: u8,
    unit: String,
    positions: Vec<Position>,
    layers: Map<String, Map<String, String>>,
}

#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
struct Position {
    id: String,
    x: f64,
    y: f64,
    finger: String,
    tap: Option<String>,
    hold: Option<Hold>,
}

#[derive(Clone, Deserialize)]
#[serde(rename_all = "lowercase")]
enum Hold {
    Layer(String),
    Modifier(String),
}

impl Workload {
    fn validate(&self) -> Result<()> {
        if self.version != 1
            || self.counts.is_empty()
            || self.counts.iter().any(|(s, n)| s.is_empty() || *n == 0)
        {
            return Err("expected a v1 workload with positive counts and nonempty tokens".into());
        }
        let mut outgoing = self.counts.clone();
        let mut incoming = self.counts.clone();
        let mut seen = Set::new();
        for (a, b, n) in &self.pairs {
            if *n == 0 || !seen.insert((a, b)) {
                return Err(format!("invalid or duplicate pair {a:?} → {b:?}"));
            }
            for (map, key) in [(&mut outgoing, a), (&mut incoming, b)] {
                let Some(left) = map.get_mut(key) else {
                    return Err(format!("unknown token {key:?}"));
                };
                *left = left
                    .checked_sub(*n)
                    .ok_or_else(|| format!("too many pairs for {key:?}"))?;
            }
        }
        // Every token must be reachable from some session start. Otherwise
        // a detached cycle can make a nonempty layer appear to cost no holds.
        let mut edges = Map::new();
        for (a, b, _) in &self.pairs {
            edges.entry(a).or_insert_with(Vec::new).push(b);
        }
        let mut pending: Vec<_> = incoming
            .iter()
            .filter(|(_, n)| **n > 0)
            .map(|(s, _)| s)
            .collect();
        let mut reachable = Set::new();
        while let Some(token) = pending.pop() {
            if reachable.insert(token) {
                if let Some(next) = edges.get(token) {
                    pending.extend(next.iter().copied());
                }
            }
        }
        if reachable.len() != self.counts.len() {
            return Err("pair cycle has no session start".into());
        }
        Ok(())
    }
}
impl Layout {
    fn validate(&self) -> Result<()> {
        if self.version != 1 || self.unit != "u" || self.positions.is_empty() {
            return Err("expected a v1 layout with positions in key units (u)".into());
        }
        let mut ids = Set::new();
        let mut triggers = Map::new();
        for p in &self.positions {
            if p.id.is_empty()
                || !ids.insert(&p.id)
                || !p.x.is_finite()
                || !p.y.is_finite()
                || !matches!(
                    p.finger.as_str(),
                    "LP" | "LR" | "LM" | "LI" | "LT" | "RT" | "RI" | "RM" | "RR" | "RP"
                )
                || p.tap.as_ref().is_some_and(String::is_empty)
            {
                return Err(format!("invalid or duplicate position {:?}", p.id));
            }
            match &p.hold {
                Some(Hold::Layer(l))
                    if l.is_empty()
                        || !self.layers.contains_key(l)
                        || triggers.insert(l, &p.id).is_some() =>
                {
                    return Err(format!("invalid or repeated layer trigger {l}"));
                }
                Some(Hold::Modifier(m)) if m.is_empty() => {
                    return Err(format!("empty modifier on {}", p.id));
                }
                _ => (),
            }
        }
        for (l, bindings) in &self.layers {
            let Some(trigger) = triggers.get(l) else {
                return Err(format!("unreachable layer {l}"));
            };
            for (id, tap) in bindings {
                if !ids.contains(id) || *trigger == id || tap.is_empty() {
                    return Err(format!("invalid binding {l}/{id}"));
                }
            }
        }
        Ok(())
    }
}

fn read<T: serde::de::DeserializeOwned>(file: &str) -> Result<T> {
    let data = fs::read(file).map_err(|e| format!("{file}: {e}"))?;
    serde_json::from_slice(&data).map_err(|e| format!("{file}: {e}"))
}
fn load_weights(path: &str) -> Result<score::effort::Weights> {
    let weights: score::effort::Weights = read(path)?;
    weights.validate()?;
    Ok(weights)
}

fn run() -> Result<()> {
    let all: Vec<_> = env::args().skip(1).collect();
    let shift = all.first().is_some_and(|arg| arg == "--shift");
    let all = &all[usize::from(shift)..];
    let usage = "usage: keyboards [--shift] [--html | --effort WEIGHTS] WORKLOAD LAYOUT...
       keyboards [--shift] --rank CONSTRAINTS WEIGHTS WORKLOAD LAYOUT";
    if all.first().is_some_and(|a| a == "--rank") {
        let [_, constraints, weights, work, layout] = all else {
            return Err(usage.into());
        };
        let constraints = read(constraints)?;
        let weights = load_weights(weights)?;
        let work: Workload = read(work)?;
        work.validate()?;
        let layout: Layout = read(layout)?;
        layout.validate()?;
        let ranking = score::optimize::rank(&layout, &work, &weights, &constraints, shift)?;
        println!(
            "{}",
            serde_json::to_string_pretty(&ranking).map_err(|e| e.to_string())?
        );
        return Ok(());
    }
    let (args, html, weights) = match all.first().map(String::as_str) {
        Some("--effort") if all.len() >= 4 => (&all[2..], false, Some(load_weights(&all[1])?)),
        Some("--html") => (&all[1..], true, None),
        Some(flag) if flag.starts_with("--") => return Err(usage.into()),
        _ => (all, false, None),
    };
    if args.len() < 2 {
        return Err(usage.into());
    }
    let work: Workload = read(&args[0])?;
    work.validate()?;
    let mut reports = Map::new();
    let mut boards = Vec::new();
    for file in &args[1..] {
        let layout: Layout = read(file)?;
        layout.validate().map_err(|e| format!("{file}: {e}"))?;
        let report = score::score(&layout, &work, shift);
        if html {
            boards.push((file.as_str(), layout, report));
        } else {
            let result = if let Some(prefs) = &weights {
                let effort = score::effort::evaluate(&layout, &report, prefs);
                if !effort.total.is_finite() || effort.total == f64::MAX {
                    return Err("effort exceeds numeric range".into());
                }
                serde_json::json!({"report":report,"effort":effort})
            } else {
                serde_json::to_value(report).map_err(|e| e.to_string())?
            };
            reports.insert(file, result);
        }
    }
    if html {
        println!("{}", score::dashboard::render(&boards));
        return Ok(());
    }
    println!(
        "{}",
        serde_json::to_string_pretty(&reports).map_err(|e| e.to_string())?
    );
    Ok(())
}
fn main() {
    if let Err(e) = run() {
        eprintln!("{e}");
        std::process::exit(1)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn mini() -> Layout {
        serde_json::from_str(include_str!("../../../examples/mini.json")).unwrap()
    }
    #[test]
    fn bad_references() {
        let mut l = mini();
        l.validate().unwrap();
        l.layers
            .get_mut("symbols")
            .unwrap()
            .insert("thumb".into(), "!".into());
        assert!(l.validate().is_err());
        let mut l = mini();
        l.positions[1].id = "home".into();
        assert!(l.validate().is_err());
    }
    #[test]
    fn impossible_totals() {
        let mut w: Workload =
            serde_json::from_str(include_str!("../../../examples/workload.json")).unwrap();
        w.validate().unwrap();
        let cycle: Workload =
            serde_json::from_str(r#"{"version":1,"counts":{";":2,"a":1},"pairs":[[";",";",2]]}"#)
                .unwrap();
        assert!(cycle.validate().is_err());
        w.pairs[0].2 = 2;
        assert!(w.validate().is_err());
    }
}
