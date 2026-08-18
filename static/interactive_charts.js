(function () {
  const colors = ["#1f77b4", "#2ca02c", "#ff7f0e", "#d62728", "#9467bd", "#17becf", "#8c564b"];
  let tooltip;

  function ensureTooltip() {
    if (!tooltip) {
      tooltip = document.createElement("div");
      tooltip.className = "sig-chart-tooltip";
      document.body.appendChild(tooltip);
    }
    return tooltip;
  }

  function showTooltip(event, html) {
    const tip = ensureTooltip();
    tip.innerHTML = html;
    tip.style.left = `${event.clientX + 14}px`;
    tip.style.top = `${event.clientY + 14}px`;
    tip.classList.add("visible");
  }

  function hideTooltip() {
    if (tooltip) tooltip.classList.remove("visible");
  }

  function formatNumber(value) {
    const numeric = Number(value);
    if (Number.isNaN(numeric)) return value;
    return new Intl.NumberFormat("es-MX", { maximumFractionDigits: 2 }).format(numeric);
  }

  function detailRows(detail) {
    if (!detail) return "";
    return Object.entries(detail)
      .map(([key, value]) => `<br>${key}: ${formatNumber(value)}`)
      .join("");
  }

  function tooltipContent(label, metricLabel, value, detail) {
    return `<strong>${label}</strong><br>${metricLabel}: ${formatNumber(value)}${detailRows(detail)}`;
  }

  function trimLabel(label, maxLength) {
    const text = String(label || "");
    if (text.length <= maxLength) return text;
    return `${text.slice(0, Math.max(1, maxLength - 1))}...`;
  }

  function svgEl(name, attrs = {}) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", name);
    Object.entries(attrs).forEach(([key, value]) => el.setAttribute(key, value));
    return el;
  }

  function addText(svg, text, x, y, attrs = {}) {
    const node = svgEl("text", { x, y, ...attrs });
    node.textContent = text;
    svg.appendChild(node);
    return node;
  }

  function addLegend(svg, items, x, y) {
    if (!items || !items.length) return;
    items.forEach((item, index) => {
      const rowY = y + index * 22;
      if (item.shape === "line") {
        svg.appendChild(svgEl("line", { x1: x, y1: rowY - 4, x2: x + 22, y2: rowY - 4, stroke: item.color, "stroke-width": 3 }));
      } else {
        svg.appendChild(svgEl("circle", { cx: x + 10, cy: rowY - 4, r: 6, fill: item.color }));
      }
      addText(svg, item.label, x + 30, rowY, { class: "axis-label" });
    });
  }

  function chartShell(container, chart) {
    container.innerHTML = "";
    const svg = svgEl("svg", {
      viewBox: "0 0 760 420",
      role: "img",
      "aria-label": chart.title || "Gráfica",
    });
    container.appendChild(svg);
    addText(svg, chart.title || "", 28, 32, { class: "chart-title" });
    return svg;
  }

  function maxValue(values) {
    return Math.max(1, ...values.map((value) => Number(value) || 0));
  }

  function renderHorizontalBar(container, chart) {
    const svg = chartShell(container, chart);
    const labels = chart.labels || [];
    const values = chart.values || [];
    const left = 210;
    const top = 58;
    const width = 500;
    const rowHeight = Math.max(22, Math.min(42, 300 / Math.max(1, labels.length)));
    const max = maxValue(values);

    addText(svg, chart.xLabel || "", left, 392, { class: "axis-label" });
    addHorizontalTicks(svg, left, top, width, labels.length * rowHeight, max);
    labels.forEach((label, index) => {
      const value = Number(values[index]) || 0;
      const detail = chart.details ? chart.details[index] : null;
      const y = top + index * rowHeight;
      const barWidth = (value / max) * width;
      addText(svg, trimLabel(label, 27), 24, y + rowHeight * 0.65, { class: "axis-label small" });
      const rect = svgEl("rect", {
        x: left,
        y,
        width: Math.max(2, barWidth),
        height: rowHeight * 0.62,
        rx: 4,
        fill: colors[index % colors.length],
      });
      rect.addEventListener("mousemove", (event) => showTooltip(event, tooltipContent(label, chart.xLabel, value, detail)));
      rect.addEventListener("mouseleave", hideTooltip);
      svg.appendChild(rect);
      addText(svg, formatNumber(value), left + barWidth + 8, y + rowHeight * 0.5, { class: "value-label" });
    });
  }

  function renderVerticalBar(container, chart) {
    const svg = chartShell(container, chart);
    const labels = chart.labels || [];
    const values = chart.values || [];
    const left = 58;
    const top = 58;
    const width = 650;
    const height = 285;
    const max = maxValue(values);
    const barSlot = width / Math.max(1, labels.length);
    const barWidth = Math.max(14, Math.min(42, barSlot * 0.62));

    addAxes(svg, left, top, width, height, chart.xLabel, chart.yLabel);
    addYAxisTicks(svg, left, top, width, height, max);
    labels.forEach((label, index) => {
      const value = Number(values[index]) || 0;
      const detail = chart.details ? chart.details[index] : null;
      const barHeight = (value / max) * height;
      const x = left + index * barSlot + (barSlot - barWidth) / 2;
      const y = top + height - barHeight;
      const rect = svgEl("rect", { x, y, width: barWidth, height: barHeight, rx: 4, fill: colors[index % colors.length] });
      rect.addEventListener("mousemove", (event) => showTooltip(event, tooltipContent(label, chart.yLabel, value, detail)));
      rect.addEventListener("mouseleave", hideTooltip);
      svg.appendChild(rect);
      addText(svg, formatNumber(value), x + barWidth / 2, y - 7, { class: "value-label top", "text-anchor": "middle" });
      addText(svg, trimLabel(label, 12), x + barWidth / 2, 372, {
        class: "axis-label tick",
        "text-anchor": "middle",
        transform: `rotate(-25 ${x + barWidth / 2} 372)`,
      });
    });
  }

  function addAxes(svg, left, top, width, height, xLabel, yLabel) {
    svg.appendChild(svgEl("line", { x1: left, y1: top + height, x2: left + width, y2: top + height, class: "axis-line" }));
    svg.appendChild(svgEl("line", { x1: left, y1: top, x2: left, y2: top + height, class: "axis-line" }));
    addText(svg, xLabel || "", left + width / 2, 405, { class: "axis-label", "text-anchor": "middle" });
    addText(svg, yLabel || "", 18, top + height / 2, { class: "axis-label", transform: `rotate(-90 18 ${top + height / 2})`, "text-anchor": "middle" });
  }

  function addYAxisTicks(svg, left, top, width, height, max) {
    const steps = 4;
    for (let i = 0; i <= steps; i += 1) {
      const value = (max / steps) * i;
      const y = top + height - (i / steps) * height;
      svg.appendChild(svgEl("line", { x1: left, y1: y, x2: left + width, y2: y, class: "grid-line" }));
      addText(svg, formatNumber(value), left - 8, y + 4, { class: "axis-label tick", "text-anchor": "end" });
    }
  }

  function addHorizontalTicks(svg, left, top, width, height, max) {
    const steps = 4;
    for (let i = 0; i <= steps; i += 1) {
      const value = (max / steps) * i;
      const x = left + (i / steps) * width;
      svg.appendChild(svgEl("line", { x1: x, y1: top - 8, x2: x, y2: top + height, class: "grid-line" }));
      addText(svg, formatNumber(value), x, top + height + 18, { class: "axis-label tick", "text-anchor": "middle" });
    }
  }

  function renderLine(container, chart) {
    const svg = chartShell(container, chart);
    const labels = chart.labels || [];
    const values = chart.values || [];
    const left = 64;
    const top = 58;
    const width = 640;
    const height = 282;
    const max = maxValue(values);
    const realMax = Math.max(...values.map((value) => Number(value) || 0));
    const step = width / Math.max(1, values.length - 1);
    const points = values.map((value, index) => {
      const x = left + index * step;
      const y = top + height - ((Number(value) || 0) / max) * height;
      return [x, y];
    });

    addAxes(svg, left, top, width, height, chart.xLabel, chart.yLabel);
    addYAxisTicks(svg, left, top, width, height, max);
    svg.appendChild(svgEl("polyline", { points: points.map((p) => p.join(",")).join(" "), fill: "none", stroke: colors[0], "stroke-width": 3 }));
    const maxIndex = values.findIndex((value) => Number(value) === realMax);
    points.forEach(([x, y], index) => {
      const detail = chart.details ? chart.details[index] : null;
      const circle = svgEl("circle", { cx: x, cy: y, r: 5, fill: colors[0] });
      circle.addEventListener("mousemove", (event) => showTooltip(event, tooltipContent(labels[index], chart.yLabel, values[index], detail)));
      circle.addEventListener("mouseleave", hideTooltip);
      svg.appendChild(circle);
      if (index % Math.ceil(labels.length / 8 || 1) === 0) {
        addText(svg, trimLabel(labels[index], 10), x, 372, { class: "axis-label tick", "text-anchor": "middle" });
      }
    });
    if (maxIndex >= 0 && points[maxIndex]) {
      const [x, y] = points[maxIndex];
      svg.appendChild(svgEl("line", { x1: x, y1: y, x2: x, y2: top + height, stroke: "#94a3b8", "stroke-dasharray": "4 4" }));
      addText(svg, `Máximo: ${formatNumber(values[maxIndex])}`, Math.min(x + 8, 610), Math.max(y - 10, 55), { class: "value-label top" });
    }
  }

  function renderPie(container, chart) {
    const svg = chartShell(container, chart);
    const labels = chart.labels || [];
    const values = (chart.values || []).map((value) => Number(value) || 0);
    const total = values.reduce((sum, value) => sum + value, 0) || 1;
    const cx = 265;
    const cy = 218;
    const radius = 124;
    let angle = -Math.PI / 2;

    values.forEach((value, index) => {
      const detail = chart.details ? chart.details[index] : null;
      const slice = (value / total) * Math.PI * 2;
      const end = angle + slice;
      const large = slice > Math.PI ? 1 : 0;
      const x1 = cx + radius * Math.cos(angle);
      const y1 = cy + radius * Math.sin(angle);
      const x2 = cx + radius * Math.cos(end);
      const y2 = cy + radius * Math.sin(end);
      const path = svgEl("path", {
        d: `M ${cx} ${cy} L ${x1} ${y1} A ${radius} ${radius} 0 ${large} 1 ${x2} ${y2} Z`,
        fill: colors[index % colors.length],
      });
      path.addEventListener("mousemove", (event) => showTooltip(event, `<strong>${labels[index]}</strong><br>Casos: ${formatNumber(value)}<br>Porcentaje: ${((value / total) * 100).toFixed(1)}%${detailRows(detail)}`));
      path.addEventListener("mouseleave", hideTooltip);
      svg.appendChild(path);
      angle = end;
    });

    labels.forEach((label, index) => {
      const y = 105 + index * 28;
      const pct = ((values[index] / total) * 100).toFixed(1);
      svg.appendChild(svgEl("rect", { x: 470, y: y - 13, width: 14, height: 14, rx: 3, fill: colors[index % colors.length] }));
      addText(svg, `${trimLabel(label, 18)}: ${formatNumber(values[index])} (${pct}%)`, 492, y, { class: "axis-label" });
    });
  }

  function renderScatter(container, chart) {
    const svg = chartShell(container, chart);
    const points = chart.points || [];
    const line = chart.line || [];
    const left = 64;
    const top = 58;
    const width = 640;
    const height = 282;
    const xs = [...points.map((p) => Number(p.x)), ...line.map((p) => Number(p.x))];
    const ys = [...points.map((p) => Number(p.y)), ...line.map((p) => Number(p.y))];
    const minX = Math.min(...xs);
    const maxX = Math.max(...xs);
    const minY = Math.min(...ys);
    const maxY = Math.max(...ys);
    const scaleX = (x) => left + ((x - minX) / Math.max(1, maxX - minX)) * width;
    const scaleY = (y) => top + height - ((y - minY) / Math.max(1, maxY - minY)) * height;

    addAxes(svg, left, top, width, height, chart.xLabel, chart.yLabel);
    addMinMaxLabels(svg, left, top, width, height, minX, maxX, minY, maxY);
    addLegend(svg, chart.legend, 530, 64);
    if (line.length) {
      svg.appendChild(svgEl("polyline", {
        points: line.map((p) => `${scaleX(Number(p.x))},${scaleY(Number(p.y))}`).join(" "),
        fill: "none",
        stroke: colors[3],
        "stroke-width": 3,
      }));
    }
    points.forEach((point, index) => {
      const circle = svgEl("circle", { cx: scaleX(Number(point.x)), cy: scaleY(Number(point.y)), r: 4.5, fill: colors[index % colors.length], opacity: 0.78 });
      circle.addEventListener("mousemove", (event) => showTooltip(event, `<strong>${point.label || "Punto"}</strong><br>${chart.xLabel}: ${formatNumber(point.x)}<br>${chart.yLabel}: ${formatNumber(point.y)}${detailRows(point.detail)}`));
      circle.addEventListener("mouseleave", hideTooltip);
      svg.appendChild(circle);
    });
  }

  function renderHeatmap(container, chart) {
    const svg = chartShell(container, chart);
    const matrix = chart.matrix || [];
    const xLabels = chart.xLabels || [];
    const yLabels = chart.yLabels || [];
    const max = maxValue(matrix.flat());
    const left = 215;
    const top = 95;
    const cell = 92;

    matrix.forEach((row, y) => {
      row.forEach((value, x) => {
        const intensity = (Number(value) || 0) / max;
        const rect = svgEl("rect", {
          x: left + x * cell,
          y: top + y * cell,
          width: cell,
          height: cell,
          fill: `rgba(31, 119, 180, ${0.2 + intensity * 0.75})`,
          stroke: "#ffffff",
        });
        rect.addEventListener("mousemove", (event) => showTooltip(event, `<strong>${yLabels[y]} / ${xLabels[x]}</strong><br>Casos: ${formatNumber(value)}`));
        rect.addEventListener("mouseleave", hideTooltip);
        svg.appendChild(rect);
        addText(svg, formatNumber(value), left + x * cell + cell / 2, top + y * cell + cell / 2 + 5, { class: "heat-label", "text-anchor": "middle" });
      });
    });
    xLabels.forEach((label, x) => addText(svg, label, left + x * cell + cell / 2, top - 14, { class: "axis-label", "text-anchor": "middle" }));
    yLabels.forEach((label, y) => addText(svg, label, left - 14, top + y * cell + cell / 2 + 5, { class: "axis-label", "text-anchor": "end" }));
  }

  function renderClusterScatter(container, chart) {
    const svg = chartShell(container, chart);
    const points = chart.points || [];
    const left = 64;
    const top = 58;
    const width = 640;
    const height = 282;
    const xs = points.map((p) => Number(p.x));
    const ys = points.map((p) => Number(p.y));
    const minX = Math.min(...xs);
    const maxX = Math.max(...xs);
    const minY = Math.min(...ys);
    const maxY = Math.max(...ys);
    const scaleX = (x) => left + ((x - minX) / Math.max(1, maxX - minX)) * width;
    const scaleY = (y) => top + height - ((y - minY) / Math.max(1, maxY - minY)) * height;

    addAxes(svg, left, top, width, height, chart.xLabel, chart.yLabel);
    addMinMaxLabels(svg, left, top, width, height, minX, maxX, minY, maxY);
    addClusterLegend(svg, points);
    addText(svg, chart.sizeLabel || "Tamaño = valor", 610, 168, { class: "axis-label" });
    points.forEach((point) => {
      const group = Number(point.group) || 0;
      const radius = Math.max(5, Math.min(17, Math.sqrt(Number(point.size) || 1) * 1.8));
      const cx = scaleX(Number(point.x));
      const cy = scaleY(Number(point.y));
      const circle = svgEl("circle", { cx, cy, r: radius, fill: colors[group % colors.length], opacity: 0.78 });
      circle.addEventListener("mousemove", (event) => showTooltip(event, `<strong>${point.label}</strong><br>Cluster: ${point.group}<br>${chart.xLabel}: ${formatNumber(point.x)}<br>${chart.yLabel}: ${formatNumber(point.y)}${detailRows(point.detail)}`));
      circle.addEventListener("mouseleave", hideTooltip);
      svg.appendChild(circle);
      if (radius >= 10) {
        addText(svg, point.label, cx + radius + 4, cy + 4, { class: "axis-label tick" });
      }
    });
  }

  function addMinMaxLabels(svg, left, top, width, height, minX, maxX, minY, maxY) {
    addText(svg, formatNumber(minX), left, top + height + 18, { class: "axis-label tick", "text-anchor": "middle" });
    addText(svg, formatNumber(maxX), left + width, top + height + 18, { class: "axis-label tick", "text-anchor": "middle" });
    addText(svg, formatNumber(minY), left - 8, top + height, { class: "axis-label tick", "text-anchor": "end" });
    addText(svg, formatNumber(maxY), left - 8, top + 4, { class: "axis-label tick", "text-anchor": "end" });
  }

  function addClusterLegend(svg, points) {
    const groups = [...new Set(points.map((point) => String(point.group)))].sort();
    groups.forEach((group, index) => {
      const y = 65 + index * 24;
      svg.appendChild(svgEl("circle", { cx: 610, cy: y - 4, r: 6, fill: colors[(Number(group) || 0) % colors.length] }));
      addText(svg, `Cluster ${group}`, 624, y, { class: "axis-label" });
    });
  }

  const renderers = {
    "bar-horizontal": renderHorizontalBar,
    "bar": renderVerticalBar,
    "line": renderLine,
    "pie": renderPie,
    "scatter": renderScatter,
    "heatmap": renderHeatmap,
    "cluster-scatter": renderClusterScatter,
  };

  function renderAllCharts() {
    document.querySelectorAll("[data-chart-source]").forEach((container) => {
      const source = document.getElementById(container.dataset.chartSource);
      if (!source) return;
      const chart = JSON.parse(source.textContent);
      const renderer = renderers[chart.type] || renderVerticalBar;
      renderer(container, chart);
    });
  }

  document.addEventListener("DOMContentLoaded", renderAllCharts);
})();
