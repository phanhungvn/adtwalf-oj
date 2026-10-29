/**
 * ADTWALF Online Judge - Tools Hub V1
 * 1. PDF Watermark Processor (Logo & Footer)
 * 2. Interactive Online Graph Sketcher (Competitive Programming)
 */

$(document).ready(function() {
    initToolsTabs();
    initPdfWatermark();
    initGraphSketcher();
});

/* ==========================================================================
   1. Tools Tabs Switching
   ========================================================================== */
function initToolsTabs() {
    $('.tool-tab-btn').on('click', function() {
        var tool = $(this).data('tool');
        $('.tool-tab-btn').removeClass('active');
        $(this).addClass('active');

        if (tool === 'pdf') {
            $('#tool-panel-graph').hide();
            $('#tool-panel-pdf').fadeIn(200);
        } else if (tool === 'graph') {
            $('#tool-panel-pdf').hide();
            $('#tool-panel-graph').fadeIn(200);
        }
    });
}

/* ==========================================================================
   2. Tool 1: PDF Watermark Processing
   ========================================================================== */
function initPdfWatermark() {
    var $dropzone = $('#wm-dropzone');
    var $input = $('#wm-pdf-input');
    var $emptyView = $('#wm-empty-view');
    var $fileView = $('#wm-file-view');
    var $filename = $('#wm-filename');
    var $filesize = $('#wm-filesize');
    var $removeBtn = $('#wm-remove-btn');
    var $submitBtn = $('#wm-submit-btn');
    var $form = $('#pdf-watermark-form');
    var $loading = $('#wm-loading');
    var $result = $('#wm-result');
    var countdownInterval = null;

    function formatBytes(bytes) {
        if (!bytes || bytes === 0) return '0 B';
        var k = 1024;
        var sizes = ['B', 'KB', 'MB', 'GB'];
        var i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    function handleSelectedFile(file) {
        if (!file) return;
        if (!file.name.toLowerCase().endsWith('.pdf')) {
            alert('Vui lòng chỉ chọn file định dạng PDF (.pdf)!');
            $input.val('');
            $submitBtn.prop('disabled', true);
            return;
        }
        if (file.size > 35 * 1024 * 1024) {
            alert('Dung lượng file PDF vượt quá 35MB!');
            $input.val('');
            $submitBtn.prop('disabled', true);
            return;
        }
        $filename.text(file.name);
        $filesize.text(formatBytes(file.size));
        $emptyView.hide();
        $fileView.show();
        $submitBtn.prop('disabled', false);
    }

    $dropzone.on('click', function(e) {
        if (e.target !== $input[0] && !$(e.target).closest('#wm-remove-btn').length) {
            $input.trigger('click');
        }
    });

    $input.on('change', function() {
        if (this.files && this.files[0]) {
            handleSelectedFile(this.files[0]);
        }
    });

    // Drag and drop
    $dropzone.on('dragover dragenter', function(e) {
        e.preventDefault();
        e.stopPropagation();
        $dropzone.addClass('is-dragover');
    });

    $dropzone.on('dragleave dragend drop', function(e) {
        e.preventDefault();
        e.stopPropagation();
        $dropzone.removeClass('is-dragover');
    });

    $dropzone.on('drop', function(e) {
        var dt = e.originalEvent.dataTransfer;
        if (dt && dt.files && dt.files.length) {
            var file = dt.files[0];
            try { $input[0].files = dt.files; } catch (err) {}
            handleSelectedFile(file);
        }
    });

    $removeBtn.on('click', function(e) {
        e.preventDefault();
        e.stopPropagation();
        $input.val('');
        $fileView.hide();
        $emptyView.show();
        $submitBtn.prop('disabled', true);
    });

    // Form submission
    $form.on('submit', function(e) {
        e.preventDefault();
        if (!$input[0].files || !$input[0].files[0]) {
            alert('Vui lòng chọn một file PDF!');
            return;
        }

        var formData = new FormData($form[0]);
        $form.slideUp(200);
        $loading.fadeIn(200);

        $.ajax({
            url: '/tools/pdf/watermark/',
            type: 'POST',
            data: formData,
            processData: false,
            contentType: false,
            headers: {
                'X-CSRFToken': $('input[name="csrfmiddlewaretoken"]').val()
            },
            success: function(res) {
                $loading.hide();
                if (res.success) {
                    $('#wm-result-info').text(res.filename + ' (' + res.pages + ' trang, ' + res.size_str + ')');
                    $('#wm-btn-preview').attr('href', res.preview_url);
                    $('#wm-btn-download').attr('href', res.download_url);

                    if (res.thumbnail) {
                        $('#wm-thumb-img').attr('src', 'data:image/png;base64,' + res.thumbnail);
                        $('#wm-thumb-box').show();
                    } else {
                        $('#wm-thumb-box').hide();
                    }

                    // Start 30-minute countdown (1800s)
                    startCountdown(res.expires_in || 1800);
                    $result.fadeIn(250);
                } else {
                    alert(res.error || 'Đã có lỗi xảy ra.');
                    $form.slideDown(200);
                }
            },
            error: function(xhr) {
                $loading.hide();
                var msg = 'Lỗi hệ thống khi xử lý PDF.';
                try {
                    var r = JSON.parse(xhr.responseText);
                    if (r.error) msg = r.error;
                } catch(e) {}
                alert(msg);
                $form.slideDown(200);
            }
        });
    });

    function startCountdown(totalSeconds) {
        if (countdownInterval) clearInterval(countdownInterval);
        var remaining = totalSeconds;

        function updateBadge() {
            var m = Math.floor(remaining / 60);
            var s = remaining % 60;
            var str = (m < 10 ? '0' : '') + m + ':' + (s < 10 ? '0' : '') + s;
            $('#wm-timer-text').text('Còn lại ' + str);
            if (remaining <= 0) {
                clearInterval(countdownInterval);
                $('#wm-timer-text').text('Đã hết hạn 30 phút');
                $('#wm-timer-badge').css('background', '#fee2e2').css('color', '#dc2626');
            }
            remaining--;
        }

        updateBadge();
        countdownInterval = setInterval(updateBadge, 1000);
    }

    $('#wm-btn-restart').on('click', function() {
        if (countdownInterval) clearInterval(countdownInterval);
        $result.hide();
        $input.val('');
        $fileView.hide();
        $emptyView.show();
        $submitBtn.prop('disabled', true);
        $form.slideDown(200);
    });
}

/* ==========================================================================
   3. Tool 2: Graph Sketcher Online (Interactive SVG Engine)
   ========================================================================== */
function initGraphSketcher() {
    var svg = document.getElementById('graph-svg');
    var $svg = $(svg);
    var $edgesGroup = $('#edges-group');
    var $labelsGroup = $('#edge-labels-group');
    var $nodesGroup = $('#nodes-group');

    // Graph Data Model
    var nodes = []; // [{ id: 1, label: "1", x: 200, y: 150 }]
    var edges = []; // [{ from: 1, to: 2, weight: 1 }]
    var nextNodeId = 1;

    // State
    var currentMode = 'node'; // 'node' | 'edge' | 'move' | 'delete'
    var isDirected = false;
    var isWeighted = false;
    var selectedNodeForEdge = null;
    var draggedNode = null;
    var dragOffset = { x: 0, y: 0 };

    var hintMessages = {
        node: 'Chế độ Thêm đỉnh: Nhấp chuột vào bất kỳ vị trí nào trên khung vẽ để tạo đỉnh mới (1, 2, 3...)',
        edge: 'Chế độ Nối cạnh: Nhấp vào đỉnh nguồn, sau đó nhấp vào đỉnh đích để tạo cạnh',
        move: 'Chế độ Di chuyển: Kéo thả các đỉnh để sắp xếp lại bố cục đồ thị',
        delete: 'Chế độ Xóa: Nhấp vào đỉnh hoặc cạnh bất kỳ để xóa bỏ khỏi đồ thị'
    };

    // Mode Buttons
    $('.graph-tool-btn[data-mode]').on('click', function() {
        $('.graph-tool-btn[data-mode]').removeClass('active');
        $(this).addClass('active');
        currentMode = $(this).data('mode');
        resetEdgeSelection();
        $('#hint-text').text(hintMessages[currentMode] || '');
        $svg.css('cursor', currentMode === 'move' ? 'grab' : (currentMode === 'delete' ? 'not-allowed' : 'crosshair'));
    });

    // Directed Toggle
    $('#btn-toggle-directed').on('click', function() {
        isDirected = !isDirected;
        $(this).toggleClass('is-active', isDirected);
        $('#label-directed').text(isDirected ? 'Có hướng (Directed)' : 'Vô hướng (Undirected)');
        render();
    });

    // Weighted Toggle
    $('#btn-toggle-weighted').on('click', function() {
        isWeighted = !isWeighted;
        $(this).toggleClass('is-active', isWeighted);
        $('#label-weighted').text(isWeighted ? 'Có trọng số (Weighted)' : 'Không trọng số (Unweighted)');
        render();
    });

    function resetEdgeSelection() {
        selectedNodeForEdge = null;
        $nodesGroup.find('.graph-node').removeClass('is-selected');
    }

    function getSvgCoordinates(e) {
        var rect = svg.getBoundingClientRect();
        return {
            x: Math.round(e.clientX - rect.left),
            y: Math.round(e.clientY - rect.top)
        };
    }

    function addNode(x, y) {
        var id = nextNodeId++;
        nodes.push({
            id: id,
            label: String(id),
            x: Math.max(30, Math.min(x, svg.clientWidth - 30)),
            y: Math.max(30, Math.min(y, svg.clientHeight - 30))
        });
        render();
    }

    function addEdge(u, v) {
        if (u === v) return; // Ignore self loops for simplicity

        // Check if edge already exists
        var exists = edges.some(function(e) {
            return (e.from === u && e.to === v) || (!isDirected && e.from === v && e.to === u);
        });
        if (exists) return;

        var weight = 1;
        if (isWeighted) {
            var w = prompt('Nhập trọng số cho cạnh (' + u + ' -> ' + v + '):', '1');
            if (w === null) return;
            weight = parseInt(w, 10) || 1;
        }

        edges.push({ from: u, to: v, weight: weight });
        render();
    }

    function removeNode(id) {
        nodes = nodes.filter(function(n) { return n.id !== id; });
        edges = edges.filter(function(e) { return e.from !== id && e.to !== id; });
        render();
    }

    function removeEdge(from, to) {
        edges = edges.filter(function(e) {
            return !(e.from === from && e.to === to) && !(!isDirected && e.from === to && e.to === from);
        });
        render();
    }

    // Canvas click
    $svg.on('click', function(e) {
        if (currentMode === 'node' && e.target === svg || e.target.id === 'svg-bg') {
            var pt = getSvgCoordinates(e);
            addNode(pt.x, pt.y);
        }
    });

    // Node interactions
    $nodesGroup.on('mousedown', '.graph-node', function(e) {
        var nodeId = parseInt($(this).data('id'), 10);
        var node = nodes.find(function(n) { return n.id === nodeId; });

        if (currentMode === 'move') {
            draggedNode = node;
            var pt = getSvgCoordinates(e);
            dragOffset = { x: pt.x - node.x, y: pt.y - node.y };
            $svg.css('cursor', 'grabbing');
        }
    });

    $nodesGroup.on('click', '.graph-node', function(e) {
        e.stopPropagation();
        var nodeId = parseInt($(this).data('id'), 10);

        if (currentMode === 'edge') {
            if (!selectedNodeForEdge) {
                selectedNodeForEdge = nodeId;
                $(this).addClass('is-selected');
                $('#hint-text').text('Đã chọn đỉnh ' + nodeId + '. Hãy nhấp vào đỉnh thứ hai để tạo cạnh!');
            } else {
                addEdge(selectedNodeForEdge, nodeId);
                resetEdgeSelection();
                $('#hint-text').text(hintMessages.edge);
            }
        } else if (currentMode === 'delete') {
            removeNode(nodeId);
        }
    });

    // Edge interactions
    $edgesGroup.on('click', '.graph-edge', function(e) {
        e.stopPropagation();
        if (currentMode === 'delete') {
            var from = parseInt($(this).data('from'), 10);
            var to = parseInt($(this).data('to'), 10);
            removeEdge(from, to);
        }
    });

    $labelsGroup.on('click', '.graph-edge-weight-box', function(e) {
        e.stopPropagation();
        var from = parseInt($(this).data('from'), 10);
        var to = parseInt($(this).data('to'), 10);
        var edge = edges.find(function(ed) { return ed.from === from && ed.to === to; });
        if (edge && isWeighted) {
            var newW = prompt('Sửa trọng số cạnh (' + from + ' - ' + to + '):', edge.weight);
            if (newW !== null) {
                edge.weight = parseInt(newW, 10) || 1;
                render();
            }
        }
    });

    // Dragging
    $(window).on('mousemove', function(e) {
        if (draggedNode && currentMode === 'move') {
            var pt = getSvgCoordinates(e);
            draggedNode.x = Math.max(30, Math.min(pt.x - dragOffset.x, svg.clientWidth - 30));
            draggedNode.y = Math.max(30, Math.min(pt.y - dragOffset.y, svg.clientHeight - 30));
            renderFast();
        }
    });

    $(window).on('mouseup', function() {
        if (draggedNode) {
            draggedNode = null;
            $svg.css('cursor', 'grab');
            render();
        }
    });

    // Render SVG
    function render() {
        renderFast();
        updateCpData();
    }

    function renderFast() {
        // Render Edges
        var edgeHtml = '';
        var labelHtml = '';

        edges.forEach(function(e) {
            var u = nodes.find(function(n) { return n.id === e.from; });
            var v = nodes.find(function(n) { return n.id === e.to; });
            if (!u || !v) return;

            var markerAttr = isDirected ? ' marker-end="url(#arrowhead)"' : '';
            edgeHtml += '<g class="graph-edge" data-from="' + u.id + '" data-to="' + v.id + '">';
            edgeHtml += '<line x1="' + u.x + '" y1="' + u.y + '" x2="' + v.x + '" y2="' + v.y + '"' + markerAttr + ' />';
            edgeHtml += '</g>';

            if (isWeighted) {
                var midX = (u.x + v.x) / 2;
                var midY = (u.y + v.y) / 2;
                labelHtml += '<g class="graph-edge-weight-box" data-from="' + u.id + '" data-to="' + v.id + '">';
                labelHtml += '<rect x="' + (midX - 14) + '" y="' + (midY - 10) + '" width="28" height="20" />';
                labelHtml += '<text x="' + midX + '" y="' + midY + '">' + e.weight + '</text>';
                labelHtml += '</g>';
            }
        });

        $edgesGroup.html(edgeHtml);
        $labelsGroup.html(labelHtml);

        // Render Nodes
        var nodeHtml = '';
        nodes.forEach(function(n) {
            var isSelected = (selectedNodeForEdge === n.id) ? ' is-selected' : '';
            nodeHtml += '<g class="graph-node' + isSelected + '" data-id="' + n.id + '">';
            nodeHtml += '<circle cx="' + n.x + '" cy="' + n.y + '" r="22" />';
            nodeHtml += '<text x="' + n.x + '" y="' + n.y + '">' + n.label + '</text>';
            nodeHtml += '</g>';
        });
        $nodesGroup.html(nodeHtml);

        // Update stats
        $('#stat-node-count').text(nodes.length);
        $('#stat-edge-count').text(edges.length);
    }

    function updateCpData() {
        var n = nodes.length;
        var m = edges.length;
        var text = n + ' ' + m + '\n';

        edges.forEach(function(e) {
            text += e.from + ' ' + e.to;
            if (isWeighted) {
                text += ' ' + e.weight;
            }
            text += '\n';
        });

        $('#cp-input-display').val(text.trim());
    }

    // Copy CP Input
    $('#btn-copy-cp').on('click', function() {
        var val = $('#cp-input-display').val();
        if (!val) return;
        navigator.clipboard.writeText(val).then(function() {
            var $btn = $('#btn-copy-cp');
            var original = $btn.html();
            $btn.html('<i class="fa fa-check"></i> Đã sao chép!').css('color', '#16a34a');
            setTimeout(function() {
                $btn.html(original).css('color', '');
            }, 1800);
        });
    });

    // Import from CP Input
    $('#btn-build-graph').on('click', function() {
        var input = $('#cp-input-paste').val().trim();
        if (!input) {
            alert('Vui lòng dán dữ liệu đồ thị vào ô nhập!');
            return;
        }

        var lines = input.split('\n').map(function(l) { return l.trim(); }).filter(Boolean);
        if (lines.length === 0) return;

        var header = lines[0].split(/\s+/).map(Number);
        var n = header[0];
        if (isNaN(n) || n <= 0) {
            alert('Dòng đầu tiên phải chứa số lượng đỉnh N!');
            return;
        }

        // Reset
        nodes = [];
        edges = [];
        nextNodeId = 1;

        // Create N nodes in circle
        var cx = svg.clientWidth / 2;
        var cy = svg.clientHeight / 2;
        var r = Math.min(cx, cy) - 60;

        for (var i = 1; i <= n; i++) {
            var angle = (2 * Math.PI / n) * (i - 1) - Math.PI / 2;
            nodes.push({
                id: i,
                label: String(i),
                x: Math.round(cx + r * Math.cos(angle)),
                y: Math.round(cy + r * Math.sin(angle))
            });
            nextNodeId = i + 1;
        }

        // Parse edges
        var hasWeights = false;
        for (var idx = 1; idx < lines.length; idx++) {
            var tokens = lines[idx].split(/\s+/).map(Number);
            if (tokens.length >= 2) {
                var u = tokens[0];
                var v = tokens[1];
                var w = tokens.length >= 3 ? tokens[2] : 1;
                if (tokens.length >= 3) hasWeights = true;
                if (nodes.find(function(n) { return n.id === u; }) && nodes.find(function(n) { return n.id === v; })) {
                    edges.push({ from: u, to: v, weight: w });
                }
            }
        }

        if (hasWeights) {
            isWeighted = true;
            $('#btn-toggle-weighted').addClass('is-active');
            $('#label-weighted').text('Có trọng số (Weighted)');
        }

        render();
    });

    // Circle Layout Button
    $('#btn-circle-layout').on('click', function() {
        var n = nodes.length;
        if (n === 0) return;

        var cx = svg.clientWidth / 2;
        var cy = svg.clientHeight / 2;
        var r = Math.min(cx, cy) - 60;

        nodes.forEach(function(node, i) {
            var angle = (2 * Math.PI / n) * i - Math.PI / 2;
            node.x = Math.round(cx + r * Math.cos(angle));
            node.y = Math.round(cy + r * Math.sin(angle));
        });
        render();
    });

    // Random Graph Button
    $('#btn-random-graph').on('click', function() {
        nodes = [];
        edges = [];
        nextNodeId = 1;

        var n = 6;
        var cx = svg.clientWidth / 2;
        var cy = svg.clientHeight / 2;
        var r = Math.min(cx, cy) - 65;

        for (var i = 1; i <= n; i++) {
            var angle = (2 * Math.PI / n) * (i - 1) - Math.PI / 2;
            nodes.push({
                id: i,
                label: String(i),
                x: Math.round(cx + r * Math.cos(angle)),
                y: Math.round(cy + r * Math.sin(angle))
            });
            nextNodeId = i + 1;
        }

        // Add some random edges
        var possible = [
            [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 1], [1, 4], [2, 5]
        ];
        possible.forEach(function(pair) {
            if (Math.random() > 0.3) {
                var w = Math.floor(Math.random() * 9) + 1;
                edges.push({ from: pair[0], to: pair[1], weight: w });
            }
        });

        render();
    });

    // Clear Graph
    $('#btn-clear-graph').on('click', function() {
        if (nodes.length > 0 && !confirm('Bạn có chắc chắn muốn xóa toàn bộ đồ thị không?')) {
            return;
        }
        nodes = [];
        edges = [];
        nextNodeId = 1;
        resetEdgeSelection();
        render();
    });

    // Export SVG
    $('#btn-export-svg').on('click', function() {
        var serializer = new XMLSerializer();
        var source = serializer.serializeToString(svg);
        var blob = new Blob([source], { type: 'image/svg+xml;charset=utf-8' });
        var url = URL.createObjectURL(blob);
        var a = document.createElement('a');
        a.href = url;
        a.download = 'graph_adtwalf.svg';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
    });

    // Export PNG
    $('#btn-export-png').on('click', function() {
        var serializer = new XMLSerializer();
        var source = serializer.serializeToString(svg);
        var img = new Image();
        var svgBlob = new Blob([source], { type: 'image/svg+xml;charset=utf-8' });
        var url = URL.createObjectURL(svgBlob);

        img.onload = function() {
            var canvas = document.createElement('canvas');
            canvas.width = svg.clientWidth * 2;
            canvas.height = svg.clientHeight * 2;
            var ctx = canvas.getContext('2d');
            ctx.scale(2, 2);

            // Fill background
            var isDark = $('html').hasClass('pf-dark');
            ctx.fillStyle = isDark ? '#0b1324' : '#ffffff';
            ctx.fillRect(0, 0, canvas.width, canvas.height);

            ctx.drawImage(img, 0, 0);
            URL.revokeObjectURL(url);

            var a = document.createElement('a');
            a.download = 'graph_adtwalf.png';
            a.href = canvas.toDataURL('image/png');
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
        };
        img.src = url;
    });

    // Initialize with a neat sample graph
    $('#btn-random-graph').trigger('click');
}
