use super::{Layout, Report};
use std::{fmt::Write, path::Path};

fn escape(s: &str) -> String {
    s.replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
}

fn bounds(values: impl Iterator<Item = f64>) -> (f64, f64) {
    let (min, max) = values.fold((f64::INFINITY, f64::NEG_INFINITY), |(a, b), v| {
        (a.min(v), b.max(v))
    });
    (min, max - min + 1.)
}

fn keyboard(layout: &Layout, r: &Report, peak: u64) -> String {
    let (x0, w) = bounds(layout.positions.iter().map(|p| p.x));
    let (y0, h) = bounds(layout.positions.iter().map(|p| p.y));
    let mut svg =
        format!(r#"<svg role="img" aria-label="Physical key presses" viewBox="0 0 {w} {h}">"#);
    for p in &layout.positions {
        let n = r.presses.get(&p.id).copied().unwrap_or_default();
        let heat = if n == 0 {
            0
        } else {
            1 + (4. * n as f64 / peak as f64).floor() as u8
        };
        let token = match p.tap.as_deref() {
            Some(" ") => "Space",
            Some("Backspace") => "Bsp",
            Some(t) => t,
            None => "·",
        };
        let label = escape(&token.chars().take(5).collect::<String>());
        let size = if token.chars().count() > 2 { 0.2 } else { 0.32 };
        write!(
            svg,
            r#"<g transform="translate({} {})" class="h{heat}"><title>{} · {} · {n} presses</title>
        <rect x=".04" y=".04" width=".92" height=".92" rx=".14"/>
        <text x=".5" y=".61" font-size="{size}" class="key">{label}</text>
        <text x=".5" y=".61" font-size=".29" class="count">{n}</text></g>"#,
            p.x - x0,
            p.y - y0,
            escape(&p.id),
            escape(&p.finger)
        )
        .unwrap();
    }
    svg + "</svg>"
}

fn list(counts: &super::Map<String, u64>) -> String {
    if counts.is_empty() {
        return "None".into();
    }
    counts
        .iter()
        .map(|(key, n)| {
            format!(
                "<code>{}</code> × {n}",
                escape(if key == " " { "Space" } else { key })
            )
        })
        .collect::<Vec<_>>()
        .join(" · ")
}

pub(crate) fn render(boards: &[(&str, Layout, Report)]) -> String {
    let peak = boards
        .iter()
        .flat_map(|(_, _, r)| r.presses.values())
        .max()
        .copied()
        .unwrap_or(0);
    let max_load = boards
        .iter()
        .flat_map(|(_, _, r)| r.finger_presses.values())
        .max()
        .copied()
        .unwrap_or(0)
        .max(1);
    let mut page = include_str!("dashboard.html").to_string();
    write!(
        page,
        "<p>Shared scale · 0 to {peak} presses per key, including layer holds</p><main>"
    )
    .unwrap();
    for (i, (file, l, r)) in boards.iter().enumerate() {
        let name = escape(
            Path::new(file)
                .file_stem()
                .and_then(|s| s.to_str())
                .unwrap_or("Layout"),
        );
        write!(page,r#"<article><header><small>LAYOUT {:02}</small><h2>{name}</h2></header>
        <div class="board">{}</div>
        <section><div><strong>{}/{}</strong>Outputs covered</div><div><strong>{}</strong>Layer holds</div>
        <div><strong>{}</strong>Same-finger moves</div><div><strong>{:.2} u</strong>Same-finger travel</div></section>
        <h3>Presses by finger</h3>"#,i+1,keyboard(l,r,peak),r.covered,r.outputs,r.layer_holds,r.same_finger_moves,r.same_finger_travel_u).unwrap();
        for (hand, fingers) in [
            ("Left", ["LP", "LR", "LM", "LI", "LT"]),
            ("Right", ["RP", "RR", "RM", "RI", "RT"]),
        ] {
            write!(page, "<div class='row'><b>{hand}</b>").unwrap();
            for (finger, label) in fingers
                .iter()
                .zip(["Pinky", "Ring", "Middle", "Index", "Thumb"])
            {
                let n = r.finger_presses.get(*finger).copied().unwrap_or(0);
                write!(
                    page,
                    "<div>{label}<meter min='0' max='{max_load}' value='{n}'></meter>{n}</div>"
                )
                .unwrap();
            }
            page.push_str("</div>");
        }
        if let Some(counts) = &r.shift {
            write!(
                page,
                "<p>US Shift model · {} shifted outputs · {} Shift holds</p>",
                counts.outputs, counts.holds
            )
            .unwrap();
        }
        write!(page,"<footer>Holds by layer &nbsp; {}<br>Adjacent pairs covered &nbsp; {}/{}<br>Unsupported outputs &nbsp; {}</footer></article>",list(&r.layers),r.covered_pairs,r.pairs,list(&r.unsupported)).unwrap();
    }
    page + "</main><details><summary>How to read these estimates</summary>Compare coverage first. Missing outputs can lower apparent costs. Each consecutive run on one layer adds one trigger press. Travel sums straight-line moves between distinct consecutive tap positions assigned to the same finger, in key pitches (u). It excludes trigger movement and returns to home. Key labels show base taps. Colors combine all layers. These estimates do not measure fatigue.</details></body></html>"
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn report_escapes_inputs_and_counts_layer_keys() {
        let l: Layout = serde_json::from_str(include_str!("../../../examples/mini.json")).unwrap();
        let mut w: crate::Workload =
            serde_json::from_str(include_str!("../../../examples/workload.json")).unwrap();
        w.counts.insert("<img>".into(), 1);
        let r = super::super::score(&l, &w, false);
        assert_eq!(r.presses["home"], 3);
        assert_eq!(r.presses["thumb"], 1);
        assert_eq!(r.layers["symbols"], 1);
        let page = render(&[("<script>.json", l, r)]);
        assert!(page.contains("&lt;script&gt;") && page.contains("&lt;img&gt;"));
        assert!(!page.contains("<script") && !page.contains("<img"));
    }
}
