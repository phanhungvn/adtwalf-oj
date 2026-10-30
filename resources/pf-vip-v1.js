// pf-vip: đồng bộ màu biểu đồ rating với bảng màu thương hiệu.
// Chart.js v2 được khởi tạo inline ở trang profile nên chỉ cần chờ window.rating_chart.
(function () {
  'use strict';

  var dark = document.documentElement.classList.contains('pf-dark');
  var line = dark ? '#60a5fa' : '#2563eb';
  var dot = dark ? '#dbeafe' : '#ffffff';
  var band = dark ? 'rgba(96, 165, 250, .10)' : 'rgba(37, 99, 235, .07)';

  function paint() {
    var chart = window.rating_chart;
    if (!chart || !chart.data || !chart.data.datasets || !chart.data.datasets[0]) return false;
    var ds = chart.data.datasets[0];
    ds.borderColor = line;
    ds.borderWidth = 2.4;
    ds.pointBackgroundColor = dot;
    ds.pointBorderColor = line;
    ds.pointBorderWidth = 2;
    ds.pointRadius = 4;
    ds.pointHoverRadius = 5;
    ds.pointHoverBackgroundColor = line;
    ds.pointHoverBorderColor = dot;

    var ctx = chart.chart.ctx;
    var h = chart.chart.height || 260;
    var g = ctx.createLinearGradient(0, h, 0, 0);
    g.addColorStop(0, 'rgba(37, 99, 235, 0)');
    g.addColorStop(1, dark ? 'rgba(96, 165, 250, .26)' : 'rgba(37, 99, 235, .16)');
    ds.fill = true;
    ds.backgroundColor = g;

    var opts = chart.config && chart.config.options;
    if (opts && opts.yHighlight) {
      for (var i = 0; i < opts.yHighlight.length; i++) opts.yHighlight[i].color = band;
    }
    chart.update();
    return true;
  }

  var tries = 0;
  var timer = setInterval(function () {
    if (paint() || ++tries > 40) clearInterval(timer);
  }, 200);
})();
