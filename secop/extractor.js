({
  // Utilidades ---------------------------------------------------------------
  _limpiar: (s) => (s || "").replace(/\s+/g, " ").trim(),
  _texto(el) {
    if (!el) return "";
    const c = el.cloneNode(true);
    c.querySelectorAll("script, style").forEach((s) => s.remove());
    return this._limpiar(c.textContent);
  },
  // Convierte el windowURL de un onclick ('/ruta' + '?' + 'a=' + 'b') en una URL
  _urlModal(onclick) {
    const m = (onclick || "").match(/windowURL:\s*([^]*?),\s*(?:modalOptions|windowName)/);
    if (!m) return "";
    return m[1].replace(/'\s*\+\s*'/g, "").replace(/^\s*'|'\s*$/g, "").replace(/&amp;/g, "&");
  },
  async _leerModal(url) {
    const html = await (await fetch(url, { credentials: "include" })).text();
    const d = document.createElement("div");
    d.innerHTML = html;
    d.querySelectorAll("script, style").forEach((s) => s.remove());
    return d;
  },

  // ---------------------------------------------------------------------------
  // Pestañas bloqueadas (candado en el menú izquierdo del contrato).
  // Una pestaña habilitada tiene onclick con StepManagerGoToStep; una bloqueada
  // no lo tiene, o muestra un ícono de candado, o su clase dice Disabled/Locked.
  // Devuelve { bloqueadas: [7, 8, ...], detalle: {7: "...", ...} }
  // ---------------------------------------------------------------------------
  pestanasBloqueadas(pasos) {
    const bloqueadas = [];
    const detalle = {};
    for (const n of pasos) {
      const el = document.getElementById("stepDiv_" + n);
      if (!el) {
        bloqueadas.push(n);
        detalle[n] = "no existe stepDiv";
        continue;
      }
      const oc = el.getAttribute("onclick") || "";
      const marcas = [...el.querySelectorAll("*")].concat([el])
        .map((e) => [e.className, e.getAttribute("src"), e.getAttribute("title"), e.getAttribute("alt")].join(" "))
        .join(" ");
      const sinClick = !oc.includes("StepManagerGoToStep");
      // En SECOP II el candado es <div class="StepImage stepLockIcon">
      const candado = /stepLockIcon|\block\b|fa-lock|padlock|locked|candado|bloquead/i.test(marcas);
      const deshabilitada = /disabled|locked|inactive/i.test(el.className);
      if (sinClick || candado || deshabilitada) {
        bloqueadas.push(n);
        detalle[n] = `sinClick=${sinClick} candado=${candado} deshabilitada=${deshabilitada} clase="${el.className}"`;
      }
    }
    return { bloqueadas, detalle };
  },

  // ---------------------------------------------------------------------------
  // Búsqueda en "Contratos" (ProcurementContractManagement/Index).
  // ---------------------------------------------------------------------------
  async buscar(ref) {
    const estadoGrid = () =>
      [...document.querySelectorAll("tr[id*=grdResultList_tr]")].map((t) => t.textContent).join("|") +
      "#" + document.body.innerText.includes("No existen resultados");
    const antes = estadoGrid();
    document.getElementById("txtAllWords2Search").value = ref;
    document.getElementById("btnGoButton").click();
    for (let i = 0; i < 60; i++) {
      await new Promise((r) => setTimeout(r, 500));
      if (estadoGrid() !== antes) break;
    }
    await new Promise((r) => setTimeout(r, 800));
    return [...document.querySelectorAll("tr[id*=grdResultList_tr]")].map((tr) => {
      const i = tr.id.split("_tr").pop();
      const g = (s) => this._limpiar((tr.querySelector(`[id$=${s}_${i}]`) || {}).textContent);
      const v = tr.querySelector(`[id$=lnkViewContract_${i}]`);
      const oc = v ? v.getAttribute("onclick") || "" : "";
      return {
        referencia: g("spnMatchingResultReference"),
        proceso: g("spnMatchingResultBuyerDossierReference"),
        estado: g("spnMatchingResultState"),
        proveedor: g("spnMatchingResultSupplierName"),
        id: (oc.match(/CO1\.PCCNTR\.\d+/) || [""])[0],
      };
    });
  },

  // ---------------------------------------------------------------------------
  // Pestañas del contrato (ProcurementContractEdit/View)
  // 1 Información general, 6 Información presupuestal, 7 Ejecución del contrato
  // ---------------------------------------------------------------------------
  paso(n) {
    const t = (id) => this._texto(document.getElementById(id));
    const marcado = (name) => {
      const r = document.querySelector(`input[type=radio][name="${name}"]:checked`);
      return r ? (r.value === "true" ? "SI" : "NO") : "";
    };
    const root = document.getElementById("stphStepsPlaceHolder");

    if (n === 1) {
      const info = root ? root.innerText : "";
      const doc = (info.match(/Número de documento\s*([\d.\-]+)/) || [])[1] || "";
      const m = info.match(/Información del Proveedor contratista\s*\n\s*([^\n]+)/);
      let proveedor = m ? this._limpiar(m[1]) : "";
      // Si la tarjeta del proveedor no cargó, la línea siguiente es "Cuenta bancaria del proveedor"
      if (!proveedor || /cuenta bancaria|número de documento/i.test(proveedor)) proveedor = t("lblSupplierNameLabel_0");
      return {
        id_secop: t("spnContractUniqueIdentifier"),
        estado: t("spnContractState"),
        referencia: t("txtContractReference1Gen"),
        objeto: t("txaContractDescription1Gen"),
        tipo_contrato: t("txtBuyerDossierContractTypeP2Gen"),
        tipo_proceso: this._texto(document.querySelector("[id$=spnProcurementProfile]")),
        inicio: t("dtmbContractStart"),
        fin: t("dtmbContractEnd"),
        dias_adicionados: t("spnExtendedDays"),
        liquidacion: marcado("VB_rdbgLiquidationValue"),
        valor: t("cbxContractValue1Gen"),
        firma_entidad: t("dtmbBuyerApprovalDateTimeBox_txt"),
        proveedor,
        documento: doc,
      };
    }
    if (n === 6) {
      const bpin = [...document.querySelectorAll("[id^=txtBPINCodeValueTextBox_]")].map((e) => {
        const i = e.id.split("_").pop();
        return { codigo: this._texto(e), anio: t("selBPINYearCombo_" + i), proyecto: t("spnProjectSpan_" + i) };
      });
      return {
        destinacion: t("selExpenseTypeSelect"),
        pgn: t("cbxBudgetOriginGNBValue"),
        sgp: t("cbxBudgetOriginGSPValue"),
        sgr: t("cbxBudgetOriginGRSValue"),
        propios: t("cbxOwnResourcesAGRIValue"),
        credito: t("cbxBudgetOriginCreditResourcesValue"),
        otros: t("cbxBudgetOriginOwnResourcesValue"),
        total: t("cbxBudgetOriginTotalValue"),
        bpin,
      };
    }
    if (n === 7) {
      return { anticipo: t("cbxAdvancedPaymentValueField"), pagado: t("cbxPaidValueField") };
    }
    return {};
  },

  // ---------------------------------------------------------------------------
  // Pestaña 2 "Condiciones": garantías + número de póliza (detalle de cada una)
  // ---------------------------------------------------------------------------
  async garantias() {
    const tabla = document.getElementById("grdWarrantiesList_tbl");
    if (!tabla) return [];
    const out = [];
    for (const tr of [...tabla.querySelectorAll("tr")].slice(1)) {
      const celdas = [...tr.children].map((td) => this._texto(td));
      const idx = celdas.findIndex((c) => /^CO1\.WRT\./.test(c));
      if (idx < 0) continue;
      const reg = {
        id: celdas[idx], amparo: celdas[idx + 1], tipo: celdas[idx + 2], valor: celdas[idx + 3],
        emisor: celdas[idx + 4], fecha_fin: celdas[idx + 5], estado: celdas[idx + 6], poliza: "", asegurado: "",
      };
      const a = [...tr.querySelectorAll("a")].find((x) => /SupplierWarranty/.test(x.getAttribute("onclick") || ""));
      const url = a ? this._urlModal(a.getAttribute("onclick")) : "";
      if (url) {
        try {
          const d = await this._leerModal(url);
          const v = (id) => this._texto(d.querySelector("#" + id));
          reg.poliza = v("txtInsurancePolicyNumberValue");
          reg.asegurado = v("txtInsuredCompanyValue");
        } catch (e) {
          reg.poliza = "";
        }
      }
      out.push(reg);
    }
    return out;
  },

  // ---------------------------------------------------------------------------
  // Pestaña 8 "Modificaciones del Contrato": lista + cambios de cada una
  // ---------------------------------------------------------------------------
  async modificaciones() {
    const tabla = document.getElementById("grdContractVersionsGrid_tbl");
    if (!tabla) return [];
    const out = [];
    for (const tr of [...tabla.querySelectorAll("tr")].slice(1)) {
      const celdas = [...tr.children].map((td) => this._texto(td));
      if (celdas.length < 5 || !/^CO1\.CTRMOD\./.test(celdas[0])) continue;
      const reg = {
        ref: celdas[0], tipo: celdas[1], fecha_modificacion: celdas[2],
        fecha_aprobacion: celdas[3], estado: celdas[4], cambios: "", proposito: "",
      };
      const a = [...tr.querySelectorAll("a")].find((x) => (x.getAttribute("onclick") || "").includes("ModificationView"));
      if (a && reg.estado === "Publicado") {
        const d = await this._leerModal(this._urlModal(a.getAttribute("onclick")));
        reg.cambios = this._texto(d.querySelector("#fdsBuyerModificationDetailFieldset") || d);
        const todo = this._texto(d);
        const m = todo.match(/(?:Modification Purpose|Propósito de la modificación)\s*(.{0,300}?)\s*(?:Modification Files|Archivos de la modificación|Modification Detail|Detalle de la modificación)/);
        reg.proposito = m ? m[1] : "";
      }
      out.push(reg);
    }
    return out;
  },
})
