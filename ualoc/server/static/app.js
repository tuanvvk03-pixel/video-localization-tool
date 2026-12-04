/* UA Localizer: plain JS, no build step (same approach as the ADC web). */
(function () {
  "use strict";
  var goc = document.documentElement;
  // Đường dẫn gốc của tool, ví dụ "/chuyen-ngu" khi chạy chung tên miền với ADC web.
  var BASE = (document.body && document.body.dataset.base) || "";

  // ---- Đổi giao diện sáng / tối (nhớ trong trình duyệt) ------------------
  var nutGd = document.getElementById("doi-giao-dien");
  if (nutGd) {
    var ve = function () {
      var sang = goc.getAttribute("data-theme") !== "toi";
      nutGd.querySelector(".bieu-tuong").textContent = sang ? "☾" : "☀";
      nutGd.querySelector(".chu-nut").textContent = sang ? "Giao diện tối" : "Giao diện sáng";
    };
    nutGd.addEventListener("click", function () {
      var moi = goc.getAttribute("data-theme") === "toi" ? "sang" : "toi";
      goc.setAttribute("data-theme", moi);
      try { localStorage.setItem("ualoc-giao-dien", moi); } catch (e) {}
      ve();
    });
    ve();
  }

  // ---- Phản hồi ngay khi bấm, chặn bấm hai lần ---------------------------
  document.addEventListener("submit", function (e) {
    var f = e.target;
    if (e.defaultPrevented || f.id === "form-tao") return;
    if (f.dataset.dangGui) { e.preventDefault(); return; }
    f.dataset.dangGui = "1";
    goc.classList.add("dang-tai");
  });
  window.addEventListener("pageshow", function () {
    goc.classList.remove("dang-tai");
    document.querySelectorAll("form[data-dang-gui]").forEach(function (f) { delete f.dataset.dangGui; });
  });

  function boDau(s) {
    return (s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/\u0111/g, "d").replace(/\u0110/g, "D").toLowerCase();
  }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function mb(bytes) { return (bytes / 1048576).toFixed(1) + " MB"; }
  function docJson(id, attr, macDinh) {
    var n = typeof id === "string" ? document.getElementById(id) : id;
    try { return JSON.parse((n && n.dataset[attr]) || "null") || macDinh; } catch (e) { return macDinh; }
  }

  // Gọi API JSON của tool (POST). Trả về dữ liệu, hoặc ném lỗi có câu tiếng Việt.
  function goiApi(url, body) {
    return fetch(url, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}),
      credentials: "same-origin"
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok) {
          if (r.status === 403 && !d.error) throw new Error("Phiên đăng nhập không còn hợp lệ. Tải lại trang rồi thử lại.");
          throw new Error(d.error || ("Máy chủ báo lỗi " + r.status + "."));
        }
        return d;
      });
    }, function () {
      throw new Error("Mất kết nối tới máy chủ. Kiểm tra mạng rồi thử lại.");
    });
  }

  // Tính cách giọng (Azure VoicePersonalities) để UA chọn giọng hợp video.
  var TINH_CACH = {
    Animated: "hoạt bát", Authoritative: "uy tín", Bright: "tươi sáng", Calm: "điềm tĩnh",
    Caring: "ân cần", Casual: "tự nhiên", Cheerful: "vui vẻ", Clear: "rõ ràng", Confident: "tự tin",
    Conversational: "trò chuyện", Crisp: "rành mạch", Deep: "trầm", Energetic: "năng động",
    Engaging: "cuốn hút", Expressive: "biểu cảm", Formal: "trang trọng", Friendly: "thân thiện",
    Gentle: "dịu dàng", Husky: "khàn", Lively: "sống động", Mature: "chín chắn", Optimistic: "lạc quan",
    Passionate: "nhiệt huyết", Pleasant: "dễ chịu", Polite: "lịch sự", Positive: "tích cực",
    Professional: "chuyên nghiệp", Reliable: "đáng tin", Sincere: "chân thành", Serious: "nghiêm túc",
    Soft: "nhẹ nhàng", Soothing: "êm dịu", Strong: "mạnh mẽ", Upbeat: "sôi nổi", Versatile: "đa năng",
    Warm: "ấm áp", Youthful: "trẻ trung"
  };
  function tinhCach(tags) {
    return (tags || []).map(function (t) { return TINH_CACH[t] || t.toLowerCase(); }).join(", ");
  }

  // ---- Danh sách giọng: tải một lần cho cả trang -----------------------------
  var dsGiong = null;
  function taiGiong() {
    if (!dsGiong) {
      dsGiong = fetch(BASE + "/api/voices").then(function (r) {
        return r.json().then(function (d) {
          if (!r.ok) throw new Error(d.error || ("Lỗi " + r.status));
          return d.groups;
        });
      });
      dsGiong.catch(function () { dsGiong = null; });   // lần sau thử lại
    }
    return dsGiong;
  }

  // ---- Nghe thử: một trình phát cho cả trang ----------------------------------
  var amThanh = new Audio();
  var dangPhat = null;
  function dungPhat() {
    amThanh.pause();
    if (dangPhat) dangPhat.classList.remove("dang-phat");
    dangPhat = null;
  }
  amThanh.addEventListener("ended", dungPhat);
  function ngheThu(nut, baoLoi) {
    var name = nut.dataset.nghe;
    if (dangPhat === nut) { dungPhat(); return; }
    dungPhat();
    nut.classList.add("dang-tai-am");
    fetch(BASE + "/api/voices/" + encodeURIComponent(name) + "/preview").then(function (r) {
      if (!r.ok) return r.json().then(function (d) { throw new Error(d.error || ("Lỗi " + r.status)); });
      return r.blob();
    }).then(function (blob) {
      if (amThanh.src) URL.revokeObjectURL(amThanh.src);
      amThanh.src = URL.createObjectURL(blob);
      return amThanh.play();
    }).then(function () {
      dangPhat = nut;
      nut.classList.add("dang-phat");
    }).catch(function (e) {
      baoLoi("Không nghe thử được: " + e.message);
    }).then(function () { nut.classList.remove("dang-tai-am"); });
  }

  // =======================================================================
  // Bộ chọn giọng (dùng ở trang tạo job và ở "Thêm ngôn ngữ" của trang job)
  //   root[data-co-san] = {locale: giọng job đang dùng}: chọn giọng khác cho
  //   locale đó nghĩa là đổi giọng; giọng đang dùng không chọn lại được.
  // =======================================================================
  var KHOA_NHO = "ualoc-giong";

  function BoChonGiong(root, opts) {
    var daChon = root.querySelector(".da-chon");
    var oAn = root.querySelector(".o-an");
    var ds = root.querySelector(".ds-giong");
    var oTim = root.querySelector(".tim-giong");
    var locGioi = root.querySelector(".loc-gioi");
    var nutDungLai = root.querySelector(".dung-lai");
    var coSan = docJson(root, "coSan", {});
    var baoLoi = opts.baoLoi || function () {};
    var onDoi = opts.onDoi || function () {};

    var nhom = [];            // [{locale, language, vi, popular, voices:[...]}]
    var theoTen = {};         // voice name -> {voice, group}
    var chon = [];            // [{name, label, gender, locale, language}] theo thứ tự chọn
    var choDung = docJson(root, "chon", []);   // tên giọng cần chọn khi danh sách tải xong
    var daTai = false;
    var gioi = "";
    var tim = "";

    function nhanGiong(name) { return theoTen[name] ? theoTen[name].voice.label : name; }

    function veDaChon() {
      daChon.innerHTML = "";
      oAn.innerHTML = "";
      if (!chon.length) daChon.appendChild(el("span", "mo", coSan && Object.keys(coSan).length
        ? "Chưa chọn ngôn ngữ mới hay giọng mới nào" : "Chưa chọn ngôn ngữ nào"));
      chon.forEach(function (v) {
        var the = el("span", "the-chon");
        the.appendChild(el("b", null, v.language));
        var thay = coSan[v.locale];
        the.appendChild(el("em", null, thay ? v.label + " (thay " + nhanGiong(thay) + ")" : v.label));
        var x = el("button", null, "×");
        x.type = "button";
        x.title = "Bỏ " + v.language;
        x.dataset.bo = v.name;
        the.appendChild(x);
        daChon.appendChild(the);
        var an = el("input");
        an.type = "hidden";
        an.name = "voices";
        an.value = v.name;
        oAn.appendChild(an);
      });
      onDoi(chon.slice(), coSan);
    }

    function dangChon(name) { return chon.some(function (v) { return v.name === name; }); }

    function chonGiong(name) {
      var muc = theoTen[name];
      if (!muc) return;
      var locale = muc.group.locale;
      if (coSan[locale] === name) {
        // Giọng job đang dùng: bấm vào nghĩa là giữ giọng cũ.
        chon = chon.filter(function (v) { return v.locale !== locale; });
      } else if (dangChon(name)) {
        chon = chon.filter(function (v) { return v.name !== name; });
      } else {
        // Mỗi ngôn ngữ (locale) một giọng: chọn giọng khác thì thay giọng cũ.
        chon = chon.filter(function (v) { return v.locale !== locale; });
        chon.push({ name: name, label: muc.voice.label, gender: muc.voice.gender,
                    locale: locale, language: muc.group.language });
      }
      veDaChon();
      veDanhSach();
    }

    function khop(g) {
      if (!tim) return true;
      var hay = boDau(g.language + " " + g.vi + " " + g.locale + " " +
        g.voices.map(function (v) { return v.label; }).join(" "));
      return tim.split(/\s+/).every(function (t) { return hay.indexOf(t) >= 0; });
    }

    function veNhom(g) {
      var voices = g.voices.filter(function (v) { return !gioi || v.gender === gioi || coSan[g.locale] === v.name; });
      if (!voices.length) return null;
      var row = el("div", "nhom-giong");
      if (chon.some(function (v) { return v.locale === g.locale; })) row.classList.add("co-chon");
      var ten = el("div", "ten", g.language);
      ten.appendChild(el("span", null, (g.vi ? g.vi + " · " : "") + g.locale));
      if (coSan[g.locale]) {
        row.classList.add("da-co");
        ten.appendChild(el("span", "dang-co", "Job đang có: " + nhanGiong(coSan[g.locale])));
      }
      row.appendChild(ten);
      var cac = el("div", "cac-giong");
      voices.forEach(function (v) {
        var dangDung = coSan[g.locale] === v.name;
        var o = el("span", "giong" + (dangChon(v.name) ? " on" : "") + (dangDung ? " dang-dung" : ""));
        var b = el("button", "chon", v.label);
        b.type = "button";
        b.dataset.v = v.name;
        var tc = tinhCach(v.tags);
        b.title = v.name + (tc ? "\nGiọng " + tc : "") + (dangDung ? "\nĐang dùng trong job này" : "");
        b.appendChild(el("span", "gioi", v.gender === "Female" ? "♀" : v.gender === "Male" ? "♂" : ""));
        var n = el("button", "nghe", "▶");
        n.type = "button";
        n.title = "Nghe thử " + v.label;
        n.dataset.nghe = v.name;
        o.appendChild(b);
        o.appendChild(n);
        cac.appendChild(o);
      });
      row.appendChild(cac);
      return row;
    }

    function veDanhSach() {
      if (!daTai) return;
      var cuon = ds.scrollTop;
      ds.innerHTML = "";
      var hay = nhom.filter(function (g) { return g.popular !== null; });
      var con = nhom.filter(function (g) { return g.popular === null; });
      var phan = tim ? [["Kết quả", nhom]] : [["Thị trường hay chạy", hay], ["Tất cả ngôn ngữ", con]];
      var tong = 0;
      phan.forEach(function (p) {
        var rows = p[1].filter(khop).map(veNhom).filter(Boolean);
        if (!rows.length) return;
        ds.appendChild(el("div", "tieu-muc", p[0] + " (" + rows.length + ")"));
        rows.forEach(function (r) { ds.appendChild(r); });
        tong += rows.length;
      });
      if (!tong) ds.appendChild(el("p", "note", "Không có ngôn ngữ nào khớp với \"" + oTim.value + "\"."));
      ds.scrollTop = cuon;
    }

    ds.addEventListener("click", function (e) {
      var nghe = e.target.closest("button[data-nghe]");
      if (nghe) { ngheThu(nghe, baoLoi); return; }
      var b = e.target.closest("button[data-v]");
      if (b) chonGiong(b.dataset.v);
    });
    daChon.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-bo]");
      if (b) chonGiong(b.dataset.bo);
    });
    oTim.addEventListener("input", function () { tim = boDau(oTim.value.trim()); veDanhSach(); });
    oTim.addEventListener("keydown", function (e) { if (e.key === "Enter") e.preventDefault(); });
    locGioi.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-gioi]");
      if (!b) return;
      gioi = b.dataset.gioi;
      locGioi.querySelectorAll("button").forEach(function (x) { x.classList.toggle("on", x === b); });
      veDanhSach();
    });

    // Chọn đúng bộ giọng này (preset, lần trước). Trả về các giọng không còn trên Azure.
    function apDung(names) {
      if (!daTai) { choDung = names.slice(); return []; }
      chon = [];
      var thieu = [];
      names.forEach(function (n) {
        if (!theoTen[n]) thieu.push(n);
        else if (!dangChon(n) && coSan[theoTen[n].group.locale] !== n) chonGiong(n);
      });
      veDaChon();
      veDanhSach();
      return thieu;
    }

    var nhoLanTruoc = [];
    if (nutDungLai) {
      try { nhoLanTruoc = JSON.parse(localStorage.getItem(KHOA_NHO) || "[]"); } catch (e) {}
      nutDungLai.addEventListener("click", function () { apDung(nhoLanTruoc); });
    }

    veDaChon();
    taiGiong().then(function (groups) {
      nhom = groups;
      nhom.forEach(function (g) {
        g.voices.forEach(function (v) { theoTen[v.name] = { voice: v, group: g }; });
      });
      daTai = true;
      apDung(choDung);
      nhoLanTruoc = nhoLanTruoc.filter(function (n) { return theoTen[n]; });
      if (nutDungLai && nhoLanTruoc.length) {
        nutDungLai.hidden = false;
        nutDungLai.textContent = "Dùng lại bộ giọng lần trước (" + nhoLanTruoc.length + ")";
      }
    }).catch(function (e) {
      ds.innerHTML = "";
      ds.appendChild(el("p", "note", "Không tải được danh sách giọng: " + e.message));
    });

    return {
      chon: function () { return chon.slice(); },
      ten: function () { return chon.map(function (v) { return v.name; }); },
      apDung: apDung,
      nhoLai: function () {
        try { localStorage.setItem(KHOA_NHO, JSON.stringify(chon.map(function (v) { return v.name; }))); } catch (e) {}
      }
    };
  }

  // =======================================================================
  // Trang tạo job: preset, chọn video (một hoặc nhiều), chọn giọng, tải lên
  // =======================================================================
  function trangTao() {
    var form = document.getElementById("form-tao");
    var vung = document.getElementById("vung-tha");
    var oVideo = document.getElementById("o-video");
    var tenFile = document.getElementById("ten-file");
    var goiY = document.getElementById("goi-y-video");
    var loi = document.getElementById("loi-form");
    var tienDo = document.getElementById("tien-do");
    var nutTao = document.getElementById("nut-tao");
    var tomTat = document.getElementById("tom-tat");
    var vanPhong = document.getElementById("o-van-phong");
    var giuNguyen = document.getElementById("o-giu-nguyen");
    var maxMb = parseInt(form.dataset.maxMb, 10) || 100;

    function baoLoi(msg) {
      loi.textContent = msg;
      loi.hidden = !msg;
      if (msg) loi.scrollIntoView({ behavior: "smooth", block: "center" });
    }

    var boChon = BoChonGiong(form.querySelector("[data-bo-chon]"), {
      baoLoi: baoLoi,
      onDoi: function (chon) { capNhatTomTat(chon); }
    });

    // --- Video (một hoặc nhiều) -----------------------------------------------
    function dsFile() { return Array.prototype.slice.call(oVideo.files || []); }
    function capNhatTomTat(chon) {
      chon = chon || (boChon ? boChon.chon() : []);
      var n = dsFile().length || 1;
      if (!chon.length) { tomTat.textContent = ""; return; }
      tomTat.textContent = n > 1
        ? n + " video × " + chon.length + " ngôn ngữ → " + (n * chon.length) + " video"
        : chon.length + " ngôn ngữ → " + chon.length + " video";
    }
    function quaLon() { return dsFile().filter(function (f) { return f.size > maxMb * 1048576; }); }
    function capNhatFile() {
      var files = dsFile();
      vung.classList.toggle("co-file", files.length > 0);
      tenFile.hidden = !files.length;
      goiY.hidden = files.length > 0;
      if (files.length === 1) {
        tenFile.textContent = files[0].name + " · " + mb(files[0].size);
      } else if (files.length > 1) {
        var tong = files.reduce(function (s, f) { return s + f.size; }, 0);
        tenFile.textContent = files.length + " video · " + mb(tong) + ": " +
          files.map(function (f) { return f.name; }).join(", ");
      }
      var lon = quaLon();
      if (lon.length) baoLoi(lon.map(function (f) { return f.name + " (" + mb(f.size) + ")"; }).join(", ") +
                             " vượt giới hạn " + maxMb + " MB mỗi video.");
      else if (!loi.hidden && /MB/.test(loi.textContent)) baoLoi("");
      capNhatTomTat();
    }
    oVideo.addEventListener("change", capNhatFile);
    ["dragenter", "dragover"].forEach(function (t) {
      vung.addEventListener(t, function () { vung.classList.add("keo"); });
    });
    ["dragleave", "drop"].forEach(function (t) {
      vung.addEventListener(t, function () { vung.classList.remove("keo"); });
    });

    // --- Preset theo app ------------------------------------------------------
    var thanhPreset = document.getElementById("thanh-preset");
    var oPreset = document.getElementById("chon-preset");
    var nutLuu = document.getElementById("luu-preset");
    var nutXoa = document.getElementById("xoa-preset");
    var ghiPreset = document.getElementById("ghi-preset");
    var presets = docJson(thanhPreset, "presets", []);

    function timPreset(id) {
      return presets.filter(function (p) { return String(p.id) === String(id); })[0] || null;
    }
    function vePreset(chonId) {
      oPreset.querySelectorAll("option[value]:not([value=''])").forEach(function (o) { o.remove(); });
      presets.forEach(function (p) {
        var o = el("option", null, p.name + " · " + p.voices.length + " giọng");
        o.value = p.id;
        oPreset.appendChild(o);
      });
      oPreset.value = chonId && timPreset(chonId) ? String(chonId) : "";
      var p = timPreset(oPreset.value);
      nutXoa.hidden = !(p && p.can_edit);
    }
    oPreset.addEventListener("change", function () {
      var p = timPreset(oPreset.value);
      nutXoa.hidden = !(p && p.can_edit);
      if (!p) { ghiPreset.textContent = ""; return; }
      var thieu = boChon.apDung(p.voices);
      vanPhong.value = p.style_notes || "";
      giuNguyen.value = (p.glossary || []).join("\n");
      ghiPreset.textContent = "Đã điền giọng và văn phong theo preset \"" + p.name + "\"; vẫn chỉnh thêm được." +
        (thieu.length ? " Bỏ qua " + thieu.length + " giọng Azure không còn: " + thieu.join(", ") + "." : "");
    });
    nutLuu.addEventListener("click", function () {
      var ten = boChon.ten();
      if (!ten.length) return baoLoi("Chọn giọng đọc trước, rồi mới lưu thành preset.");
      var cu = timPreset(oPreset.value);
      var name = window.prompt("Tên preset (thường là tên app):", cu ? cu.name : "");
      if (name == null || !name.trim()) return;
      name = name.trim();
      var trung = presets.filter(function (p) { return p.name.toLowerCase() === name.toLowerCase(); })[0];
      if (trung && trung.can_edit &&
          !window.confirm("Ghi đè preset \"" + trung.name + "\" bằng giọng và văn phong đang chọn?")) return;
      nutLuu.disabled = true;
      goiApi(BASE + "/api/presets", {
        name: name, voices: ten, style_notes: vanPhong.value, glossary: giuNguyen.value
      }).then(function (d) {
        presets = d.presets;
        vePreset(d.id);
        baoLoi("");
        ghiPreset.textContent = "Đã lưu preset \"" + name + "\" (" + ten.length + " giọng). Cả team đều dùng được.";
      }).catch(function (e) { baoLoi(e.message); }).then(function () { nutLuu.disabled = false; });
    });
    nutXoa.addEventListener("click", function () {
      var p = timPreset(oPreset.value);
      if (!p || !window.confirm("Xoá preset \"" + p.name + "\"? Cả team sẽ không thấy preset này nữa.")) return;
      goiApi(BASE + "/api/presets/" + p.id + "/delete").then(function (d) {
        presets = d.presets;
        vePreset("");
        ghiPreset.textContent = "Đã xoá preset \"" + p.name + "\".";
      }).catch(function (e) { baoLoi(e.message); });
    });
    vePreset("");

    // --- Gửi: mỗi video một lần tải lên, lần lượt --------------------------------
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      if (form.dataset.dangGui) return;
      var files = dsFile();
      if (!files.length) return baoLoi("Chưa chọn video.");
      var lon = quaLon();
      if (lon.length) return baoLoi(lon.map(function (f) { return f.name; }).join(", ") +
                                    " vượt giới hạn " + maxMb + " MB mỗi video.");
      if (!boChon.chon().length) return baoLoi("Chọn ít nhất một ngôn ngữ.");
      baoLoi("");
      form.dataset.dangGui = "1";
      nutTao.disabled = true;
      oVideo.disabled = true;
      tienDo.hidden = false;
      var vach = tienDo.querySelector("i");
      var chu = tienDo.querySelector("span");
      var taoDuoc = [];       // địa chỉ trang job đã tạo
      var loiFile = [];       // "tên file: lỗi"
      var i = 0;

      function ketThuc() {
        if (taoDuoc.length) boChon.nhoLai();
        if (!loiFile.length) {
          chu.textContent = "Xong, đang mở trang tiến độ…";
          location.href = taoDuoc.length === 1 ? taoDuoc[0] : BASE + "/?da_tao=" + taoDuoc.length + "#jobs";
          return;
        }
        delete form.dataset.dangGui;
        nutTao.disabled = false;
        oVideo.disabled = false;
        tienDo.hidden = true;
        vach.style.width = "0";
        baoLoi((taoDuoc.length ? "Đã tạo " + taoDuoc.length + " job (tải lại trang để thấy trong bảng). " : "") +
               "Không tạo được:\n" + loiFile.join("\n"));
      }

      function guiTiep() {
        if (i >= files.length) return ketThuc();
        var f = files[i];
        var dau = files.length > 1 ? "Video " + (i + 1) + "/" + files.length + " (" + f.name + "): " : "";
        vach.style.width = "0";
        chu.textContent = dau + "đang tải lên…";
        var fd = new FormData(form);
        fd.delete("video");
        fd.append("video", f, f.name);
        var xhr = new XMLHttpRequest();
        xhr.open("POST", BASE + "/jobs");
        xhr.setRequestHeader("X-Ualoc-Upload", "1");
        xhr.upload.onprogress = function (ev) {
          if (!ev.lengthComputable) return;
          var pct = Math.round(ev.loaded / ev.total * 100);
          vach.style.width = pct + "%";
          chu.textContent = dau + (pct < 100 ? "đang tải lên " + pct + "% (" + mb(ev.loaded) + " / " + mb(ev.total) + ")"
                                             : "đã tải lên, đang kiểm tra video…");
        };
        xhr.onload = function () {
          var d = null;
          try { d = JSON.parse(xhr.responseText); } catch (err) {}
          if (xhr.status === 200 && d && d.redirect) {
            taoDuoc.push(d.redirect);
          } else if (xhr.status === 403) {
            // Hết phiên đăng nhập: các video sau cũng sẽ bị từ chối.
            loiFile.push(f.name + ": phiên đăng nhập không còn hợp lệ. Tải lại trang rồi gửi lại video này và các video sau.");
            return ketThuc();
          } else {
            loiFile.push(f.name + ": " + ((d && d.error) || ("máy chủ báo lỗi " + xhr.status + ".")));
          }
          i += 1;
          guiTiep();
        };
        xhr.onerror = function () {
          loiFile.push(f.name + ": mất kết nối khi tải lên (hoặc phiên đăng nhập đã hết hạn).");
          i += 1;
          guiTiep();
        };
        xhr.send(fd);
      }
      guiTiep();
    });
  }

  // =======================================================================
  // Trang job: sửa lời từng ngôn ngữ, thêm ngôn ngữ / đổi giọng, tự cập nhật
  // =======================================================================
  function vuaChu(o) {          // ô sửa cao đúng bằng nội dung, không phải cuộn
    o.style.height = "auto";
    o.style.height = (o.scrollHeight + 2) + "px";
  }
  function demKyTu(o) {
    vuaChu(o);
    var dem = o.parentNode.querySelector(".dem");
    var n = o.value.trim().length;
    var cap = parseInt(o.dataset.cap, 10) || 0;
    o.classList.toggle("da-doi", o.value.trim() !== o.defaultValue.trim());
    if (!cap) { dem.textContent = n + " ký tự"; dem.className = "dem"; return; }
    var r = n / cap;
    var muc = r > 1.25 ? ["do", "quá dài: sẽ bị nén nhanh"]
            : r > 1.15 ? ["vang", "hơi dài: đọc nhanh hơn"]
            : r < 0.75 ? ["vang", "ngắn: kết thúc sớm"]
            : ["ok", "vừa"];
    dem.className = "dem " + muc[0];
    dem.textContent = n + " / ~" + cap + " ký tự · " + muc[1];
  }

  function boSuaLoi(khoi) {
    var nutSua = khoi.querySelector(".nut-sua");
    if (!nutSua) return;
    var luu = khoi.querySelector(".luu-sua");
    var nutLuu = khoi.querySelector(".nut-luu");
    var loiSua = khoi.querySelector(".loi-sua");
    var oSua = Array.prototype.slice.call(khoi.querySelectorAll(".o-sua"));
    var chuLuu = nutLuu.textContent;

    function cheDo(sua) {
      khoi.classList.toggle("dang-sua", sua);
      nutSua.hidden = sua;
      luu.hidden = !sua;
      khoi.querySelectorAll(".loi-hien").forEach(function (n) { n.hidden = sua; });
      oSua.forEach(function (o) {
        o.hidden = !sua;
        o.parentNode.querySelector(".dem").hidden = !sua;
        if (sua) demKyTu(o);
      });
      loiSua.hidden = true;
    }
    nutSua.addEventListener("click", function () {
      khoi.open = true;
      cheDo(true);
      if (oSua[0]) oSua[0].focus();
    });
    khoi.querySelector(".nut-huy").addEventListener("click", function () {
      oSua.forEach(function (o) { o.value = o.defaultValue; o.classList.remove("da-doi"); });
      cheDo(false);
    });
    oSua.forEach(function (o) { o.addEventListener("input", function () { demKyTu(o); }); });
    nutLuu.addEventListener("click", function () {
      var lines = {};
      var trong = [];
      var doi = 0;
      oSua.forEach(function (o) {
        var t = o.value.trim();
        if (!t) trong.push(o.dataset.id);
        if (t !== o.defaultValue.trim()) doi += 1;
        lines[o.dataset.id] = t;
      });
      function bao(msg) { loiSua.textContent = msg; loiSua.hidden = !msg; }
      if (trong.length) return bao("Câu " + trong.join(", ") + " đang để trống.");
      if (!doi && !khoi.closest(".trang-thai-failed, .trang-thai-cancelled")) return bao("Chưa sửa câu nào.");
      bao("");
      nutLuu.disabled = true;
      nutLuu.textContent = "Đang lưu…";
      goiApi(khoi.dataset.url, { lines: lines }).then(function (d) {
        khoi.dataset.daLuu = "1";
        location.href = d.redirect;
      }).catch(function (e) {
        bao(e.message);
        nutLuu.disabled = false;
        nutLuu.textContent = chuLuu;
      });
    });
  }

  function trangJob() {
    var job = document.getElementById("job");
    if (!job) return;
    document.querySelectorAll("details.kich-ban").forEach(boSuaLoi);
    // Đang sửa dở mà rời trang thì hỏi lại.
    window.addEventListener("beforeunload", function (e) {
      var dangSua = Array.prototype.some.call(document.querySelectorAll("details.kich-ban.dang-sua"), function (k) {
        return !k.dataset.daLuu && k.querySelector(".o-sua.da-doi");
      });
      if (dangSua) { e.preventDefault(); e.returnValue = ""; }
    });

    // Thêm ngôn ngữ / đổi giọng: chỉ tải danh sách giọng khi mở khung.
    var them = document.getElementById("them-nn");
    if (them) {
      var form = them.querySelector("form");
      var nut = form.querySelector("button[type=submit]");
      var tomTat = form.querySelector(".tom-tat");
      var daMo = false;
      them.addEventListener("toggle", function () {
        if (!them.open || daMo) return;
        daMo = true;
        BoChonGiong(form.querySelector("[data-bo-chon]"), {
          baoLoi: function (msg) { tomTat.textContent = msg; },
          onDoi: function (chon, coSan) {
            var doiGiong = chon.filter(function (v) { return coSan[v.locale]; }).length;
            var moi = chon.length - doiGiong;
            var phan = [];
            if (moi) phan.push(moi + " ngôn ngữ mới");
            if (doiGiong) phan.push(doiGiong + " ngôn ngữ đổi giọng");
            tomTat.textContent = phan.join(", ");
            nut.disabled = !chon.length;
          }
        });
      });
    }

    if (job.dataset.dangChay !== "1") return;
    var kyHieu = job.dataset.kyHieu;
    var cho = 4000;

    function dangXem() {
      return Array.prototype.some.call(document.querySelectorAll("video"), function (v) { return !v.paused; });
    }
    function hoi() {
      fetch(BASE + "/api/jobs/" + encodeURIComponent(job.dataset.id), { cache: "no-store" }).then(function (r) {
        if (!r.ok) throw new Error(r.status);
        return r.json();
      }).then(function (d) {
        cho = 4000;
        var moi = d.status + "|" + (d.cancel ? 1 : 0) + "|" +
          d.langs.map(function (l) { return l.voice + ":" + l.status + ","; }).join("");
        if (moi !== kyHieu) {
          // Đang xem thử một video thì không tải lại giữa chừng.
          if (dangXem()) {
            var bao = document.getElementById("co-cap-nhat");
            if (!bao) {
              bao = el("button", "chinh-nut", "Có cập nhật mới: bấm để xem");
              bao.id = "co-cap-nhat";
              bao.type = "button";
              bao.style.cssText = "position:fixed;right:24px;bottom:24px;z-index:80";
              bao.addEventListener("click", function () { location.reload(); });
              document.body.appendChild(bao);
            }
          } else {
            location.reload();
            return;
          }
        }
        setTimeout(hoi, cho);
      }).catch(function () {
        cho = Math.min(cho * 2, 30000);
        setTimeout(hoi, cho);
      });
    }
    setTimeout(hoi, cho);
  }

  window.UALOC = { trangTao: trangTao, trangJob: trangJob };
})();
