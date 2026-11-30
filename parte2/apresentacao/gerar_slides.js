// Gera ENEM_Big_Data_Partes_1_e_2.pptx (15 min, Partes 1 e 2). Dados dos gráficos: dados_slides.json (gerado de benchmarks/resultados.csv).
// Uso: NODE_PATH=<node_modules com pptxgenjs, react-icons, sharp> node gerar_slides.js
const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");
const fs = require("fs");
const path = require("path");
const SKILL = process.env.PPTX_SKILL_DIR;
const { applyTheme } = require(path.join(SKILL, "scripts", "apply_theme.js"));
const D = JSON.parse(fs.readFileSync(path.join(__dirname, "dados_slides.json"), "utf8"));

const THEME = {
  name: "ENEM Big Data", headFontFace: "Cambria", bodyFontFace: "Calibri",
  colors: { dk1: "0F1B2D", lt1: "FFFFFF", dk2: "14233B", lt2: "EEF2F6", accent1: "2A78D6", accent2: "EB6834", accent3: "1BAF7A",
            accent4: "EDA100", accent5: "E87BA4", accent6: "6250D6", hlink: "2A78D6", folHlink: "6250D6" },
};
const H = THEME.colors; // hex apenas onde o PowerPoint exige (gráficos)
// variantes escuras (contraste ≥ 4,5:1 com branco) para texto/caixas sobre fundo claro; os gráficos mantêm as cores vivas
const K = (c) => ({ "1BAF7A": "11805A", "EB6834": "C4501F" }[c] || c);
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13,33" × 7,5"
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Desempenho no ENEM, 2015–2024: Partes 1 e 2"; pres.author = "Lucas Scheffer";
const C = pres.SchemeColor;

// ---------------------------------------------------------------- layouts
pres.defineSlideMaster({ title: "TITULO", background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 1.45, w: 11.7, h: 2.5, fontSize: 44, bold: true, color: C.background1, valign: "top", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.15, w: 11.7, h: 0.9, fontSize: 20, color: C.background2, valign: "top", margin: 0 }, text: "" } },
  ] });
pres.defineSlideMaster({ title: "CONTEUDO", background: { color: C.background1 },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 1.3, fontSize: 36, bold: true, color: C.text1, valign: "middle", margin: 0 }, text: "" } }],
  slideNumber: { x: 12.3, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: C.text1 } });
pres.defineSlideMaster({ title: "CONTEUDO_ESCURO", background: { color: C.text2 },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 1.3, fontSize: 36, bold: true, color: C.background1, valign: "middle", margin: 0 }, text: "" } }],
  slideNumber: { x: 12.3, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: C.background2 } });

// ---------------------------------------------------------------- utilidades
async function icone(nome, hex = "FFFFFF", px = 256) {
  const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(fa[nome], { color: "#" + hex, size: String(px) }));
  const buf = await sharp(Buffer.from(svg)).resize(px, px).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}
const EIXO = { catAxisLabelColor: "52514E", valAxisLabelColor: "52514E", catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
  catAxisLabelFontSize: 12, valAxisLabelFontSize: 12, valGridLine: { color: "E1E0D9", size: 0.75 }, catGridLine: { style: "none" },
  dataLabelFontFace: "+mn-lt", dataLabelFontSize: 12, dataLabelColor: "0F1B2D", legendFontFace: "+mn-lt", legendFontSize: 12, legendColor: "0F1B2D",
  titleFontFace: "+mn-lt" };
function cartao(slide, x, y, w, h, nome) { // cartão claro com leve sombra
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: C.background2 }, line: { color: C.background2, width: 0 },
    shadow: { type: "outer", color: "0F1B2D", opacity: 0.12, blur: 6, offset: 2, angle: 90 }, objectName: nome });
}
function estatistica(slide, x, y, w, h, numero, rotulo, cor, nome, tam = 34) {
  cartao(slide, x, y, w, h, nome + " (cartão)");
  slide.addText(numero, { x: x + 0.2, y: y + 0.1, w: w - 0.4, h: h * 0.45, fontSize: tam, bold: true, color: K(cor), fontFace: "Cambria", isTextBox: true, margin: 0, valign: "middle", objectName: nome + " (número)" });
  slide.addText(rotulo, { x: x + 0.2, y: y + h * 0.55, w: w - 0.4, h: h * 0.4, fontSize: 14, color: C.text1, isTextBox: true, margin: 0, valign: "top", objectName: nome + " (rótulo)" });
}
async function circuloIcone(slide, x, y, d, nomeIcone, cor, nome) {
  slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: cor }, line: { color: cor, width: 0 }, objectName: nome + " (círculo)" });
  slide.addImage({ data: await icone(nomeIcone), x: x + d * 0.22, y: y + d * 0.22, w: d * 0.56, h: d * 0.56, altText: nome, objectName: nome + " (ícone)" });
}
function notas(slide, txt) { slide.addNotes(txt); }

(async () => {
  // ================================================================ 1 · título
  pres.addSection({ title: "Abertura" });
  let s = pres.addSlide({ masterName: "TITULO", sectionTitle: "Abertura" });
  s.addText("Quando vale a pena o processamento distribuído, e qual banco serve melhor à análise?", { placeholder: "title" });
  s.addText("Desempenho no ENEM, 2015–2024 · Partes 1 e 2 do projeto de Big Data e Data Analytics", { placeholder: "body" });
  const chips = [["54,6 mi", "inscrições processadas"], ["10", "edições do ENEM (2015–2024)"], ["5", "tecnologias comparadas"]];
  chips.forEach(([n, r], i) => {
    const x = 0.8 + i * 3.95;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 5.3, w: 3.7, h: 1.25, rectRadius: 0.12, fill: { color: C.background1, transparency: 88 }, line: { color: C.background1, width: 0, transparency: 100 }, objectName: `Faixa ${i + 1}` });
    s.addText(n, { x: x + 0.25, y: 5.38, w: 3.2, h: 0.65, fontSize: 32, bold: true, color: C.background1, fontFace: "Cambria", isTextBox: true, margin: 0, valign: "middle", objectName: `Faixa ${i + 1} (número)` });
    s.addText(r, { x: x + 0.25, y: 6.02, w: 3.2, h: 0.4, fontSize: 14, color: C.background2, isTextBox: true, margin: 0, objectName: `Faixa ${i + 1} (rótulo)` });
  });
  s.addText("Lucas Scheffer · Novembro de 2026", { x: 0.8, y: 6.85, w: 8, h: 0.35, fontSize: 14, color: C.background2, isTextBox: true, margin: 0, objectName: "Autoria" });
  notas(s, "[0:35] Boa tarde. Vou apresentar as Partes 1 e 2 em 15 minutos. A pergunta que atravessa tudo está no título: quando o processamento distribuído compensa, e qual banco serve melhor à análise? Os números: 54,6 milhões de inscrições, dez edições do ENEM e cinco tecnologias comparadas com testes controlados.");

  // ================================================================ 2 · pergunta e roteiro
  s = pres.addSlide({ masterName: "CONTEUDO", sectionTitle: "Abertura" });
  s.addText("Uma pergunta central guia as duas partes", { placeholder: "title" });
  cartao(s, 0.6, 1.95, 5.6, 4.85, "Pergunta central");
  s.addText("A PERGUNTA", { x: 0.9, y: 2.15, w: 5, h: 0.35, fontSize: 14, bold: true, color: C.accent1, charSpacing: 3, isTextBox: true, margin: 0, objectName: "Rótulo da pergunta" });
  s.addText("Para esta base e estas consultas, quando vale a pena usar processamento distribuído, e qual modelo de armazenamento, relacional ou de documentos, serve melhor ao consumo analítico?",
    { x: 0.9, y: 2.6, w: 5.0, h: 3.9, fontSize: 24, color: C.text1, fontFace: "Cambria", italic: true, isTextBox: true, margin: 0, valign: "top", objectName: "Texto da pergunta" });
  await circuloIcone(s, 6.7, 1.95, 0.8, "FaSearch", H.accent1, "Parte 1");
  s.addText("Parte 1 · uma máquina", { x: 7.7, y: 1.95, w: 5.0, h: 0.4, fontSize: 20, bold: true, color: C.text1, isTextBox: true, margin: 0, valign: "middle", objectName: "Parte 1 (título)" });
  s.addText("Coletar, limpar e analisar 26 milhões de inscrições (2019–2024).", { x: 7.7, y: 2.4, w: 5.0, h: 0.8, fontSize: 16, color: C.text1, isTextBox: true, margin: 0, valign: "top", objectName: "Parte 1 (texto)" });
  await circuloIcone(s, 6.7, 3.9, 0.8, "FaServer", K(H.accent2), "Parte 2");
  s.addText("Parte 2 · Big Data", { x: 7.7, y: 3.9, w: 5.0, h: 0.4, fontSize: 20, bold: true, color: C.text1, isTextBox: true, margin: 0, valign: "middle", objectName: "Parte 2 (título)" });
  s.addText("HDFS e Spark, esquema estrela, Supabase × Atlas, painel e benchmarks sobre 54,6 milhões (2015–2024).", { x: 7.7, y: 4.35, w: 5.0, h: 1.0, fontSize: 16, color: C.text1, isTextBox: true, margin: 0, valign: "top", objectName: "Parte 2 (texto)" });
  s.addText("Roteiro: dados e qualidade → arquitetura → benchmarks → painel → recomendação", { x: 6.7, y: 5.85, w: 6.0, h: 0.8, fontSize: 14, color: C.text1, isTextBox: true, margin: 0, valign: "top", objectName: "Roteiro" });
  notas(s, "[0:30] A Parte 1 analisou o ENEM em uma máquina, com 26 milhões de inscrições. A Parte 2 leva a mesma base para um ambiente de Big Data e muda a pergunta: deixa de ser sobre o ENEM e passa a ser sobre a tecnologia. O roteiro: dados, arquitetura, benchmarks, painel e recomendação.");

  // ================================================================ 3 · Parte 1: dados e perguntas
  pres.addSection({ title: "Parte 1" });
  s = pres.addSlide({ masterName: "CONTEUDO", sectionTitle: "Parte 1" });
  s.addText("Parte 1: 26 milhões de inscrições e cinco perguntas sobre o ENEM", { placeholder: "title" });
  estatistica(s, 0.6, 1.95, 4.3, 1.45, "26,0 mi", "inscrições do INEP, 2019–2024", H.accent1, "Volume");
  estatistica(s, 0.6, 3.6, 4.3, 1.45, "−82%", "CSV 10,9 GB → Parquet 1,9 GB", H.accent3, "Compressão");
  estatistica(s, 0.6, 5.25, 4.3, 1.45, "2 fontes", "INEP (microdados) e IBGE (população e malhas)", H.accent2, "Fontes");
  const qs = ["Como evoluiu a nota, e a pandemia deixou efeito por região?", "Quanto renda e tipo de escola se associam à nota?", "Quantos inscritos por 100 mil habitantes, por UF?",
              "Qual o tamanho do absenteísmo e como ele varia?", "Onde a distância pública × privada é maior?"];
  qs.forEach((q, i) => {
    const y = 1.95 + i * 0.8;
    s.addShape(pres.shapes.OVAL, { x: 5.4, y: y + 0.08, w: 0.52, h: 0.52, fill: { color: C.accent1 }, line: { color: C.accent1, width: 0 }, objectName: `Pergunta ${i + 1} (círculo)` });
    s.addText(String(i + 1), { x: 5.4, y: y + 0.08, w: 0.52, h: 0.52, fontSize: 16, bold: true, color: C.background1, align: "center", valign: "middle", isTextBox: true, margin: 0, objectName: `Pergunta ${i + 1} (número)` });
    s.addText(q, { x: 6.15, y, w: 6.6, h: 0.68, fontSize: 18, color: C.text1, valign: "middle", isTextBox: true, margin: 0, objectName: `Pergunta ${i + 1} (texto)` });
  });
  notas(s, "[0:40] A fonte são os microdados do INEP, 26 milhões de inscrições de 2019 a 2024, cruzados com a população e as malhas do IBGE para calcular taxas e desenhar mapas. Só a conversão para Parquet reduziu 82% do tamanho. Estas cinco perguntas guiaram a análise.");

  // ================================================================ 4 · Parte 1: qualidade
  s = pres.addSlide({ masterName: "CONTEUDO", sectionTitle: "Parte 1" });
  s.addText("A decisão de limpeza que mais mudou a conclusão: as redações desclassificadas", { placeholder: "title" });
  const dec = [["Faltou à prova", "notas nulas, nunca imputadas (9,5 mi de linhas)"], ["Nota 0 em prova objetiva", "é cartão em branco: anulada e marcada (53 mil)"], ["Redação desclassificada", "recebe 0: marcada e fora das médias (720 mil)"]];
  dec.forEach(([t, d], i) => {
    const y = 1.95 + i * 1.2;
    cartao(s, 0.6, y, 5.9, 1.05, `Decisão ${i + 1}`);
    s.addText([{ text: t, options: { bold: true, breakLine: true } }, { text: d }], { x: 0.85, y: y + 0.08, w: 5.45, h: 0.9, fontSize: 16, color: C.text1, valign: "middle", isTextBox: true, margin: 0, objectName: `Decisão ${i + 1} (texto)` });
  });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.6, y: 5.6, w: 5.9, h: 1.15, rectRadius: 0.12, fill: { color: C.accent1 }, line: { color: C.accent1, width: 0 }, objectName: "Princípio (cartão)" });
  s.addText([{ text: "Marcar em vez de apagar: ", options: { bold: true } }, { text: "nenhuma das 26 milhões de inscrições foi removida." }], { x: 0.85, y: 5.65, w: 5.45, h: 1.05, fontSize: 18, color: C.background1, valign: "middle", isTextBox: true, margin: 0, objectName: "Princípio (texto)" });
  s.addImage({ path: path.join(__dirname, "limpeza_antes_depois_redacao.png"), x: 6.9, y: 2.0, w: 5.85, h: 5.85 / 2.57, altText: "Distribuição da nota de redação antes e depois da limpeza", objectName: "Antes × depois da redação" });
  estatistica(s, 6.9, 4.7, 5.85, 1.5, "+21 a +34 pontos", "na média de redação ao retirar as desclassificadas, a decisão de maior efeito", H.accent2, "Efeito", 32);
  notas(s, "[0:50] Cada problema de qualidade virou uma decisão registrada. A regra geral foi marcar em vez de apagar: nenhuma inscrição saiu da base. Ausentes nunca são imputados, porque quem faltou não fez a prova. Mas a decisão que mais mexeu nas conclusões foi a das redações desclassificadas, que recebem nota zero: ao separá-las, a média de redação sobe de 21 a 34 pontos. Em Matemática, as mesmas decisões quase não mudam nada.");

  // ================================================================ 5 · Parte 1: pandemia e seleção (gráficos)
  const FIG1 = (nome) => path.join(__dirname, nome);   // gerados por graficos_parte1.py (tamanho e fonte de slide)
  s = pres.addSlide({ masterName: "CONTEUDO", sectionTitle: "Parte 1" });
  s.addText("A pandemia mudou quem faz a prova, e a nota subiu junto", { placeholder: "title" });
  s.addImage({ path: FIG1("p1_inscritos_100mil.png"), x: 0.6, y: 1.9, w: 5.95, h: 3.1, altText: "Inscritos por 100 mil habitantes, 2019–2024: queda de 42% de 2020 para 2021", objectName: "Gráfico: inscritos por 100 mil" });
  s.addImage({ path: FIG1("p1_redacao_regiao.png"), x: 6.8, y: 1.9, w: 5.95, h: 3.1, altText: "Nota média da redação por região, 2019–2024: alta em todas as regiões", objectName: "Gráfico: redação por região" });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.6, y: 5.25, w: 12.15, h: 1.5, rectRadius: 0.12, fill: { color: C.accent1 }, line: { color: C.accent1, width: 0 }, objectName: "Conclusão (cartão)" });
  s.addText([{ text: "Seleção, não aprendizado: ", options: { bold: true } },
             { text: "quando as inscrições por habitante caem 42%, ficam na prova os candidatos de perfil mais favorecido, e a média sobe (redação: +58 a +78 pontos de 2019 a 2024, em todas as regiões)." }],
    { x: 0.9, y: 5.3, w: 11.6, h: 1.4, fontSize: 18, color: C.background1, valign: "middle", isTextBox: true, margin: 0, objectName: "Conclusão (texto)" });
  notas(s, "[0:50] Este é o achado que mais muda a leitura dos dados. À esquerda, as inscrições por habitante caem 42% de 2020 para 2021 e ainda não voltaram ao nível de antes da pandemia. À direita, a redação sobe em todas as regiões no mesmo período. Parece melhora, mas é seleção: quem deixou de fazer a prova era, em média, quem tinha menos renda. Por isso comparar médias entre anos exige cuidado.");

  // ================================================================ 6 · Parte 1: renda e escola (gráficos)
  s = pres.addSlide({ masterName: "CONTEUDO", sectionTitle: "Parte 1" });
  s.addText("Renda e tipo de escola moldam a nota, e a distância varia por UF", { placeholder: "title" });
  s.addImage({ path: FIG1("p1_mt_renda_rede.png"), x: 0.6, y: 1.9, w: 7.3, h: 3.5, altText: "Nota de Matemática por faixa de renda e rede da escola, 2019–2023", objectName: "Gráfico: MT por renda e rede" });
  s.addImage({ path: FIG1("p1_publica_privada_uf.png"), x: 8.25, y: 1.9, w: 4.5, h: 4.95, altText: "Vantagem da escola privada em Matemática por UF, 2023: de +64 (RR) a +157 (CE)", objectName: "Gráfico: pública × privada por UF" });
  estatistica(s, 0.6, 5.55, 3.55, 1.2, "44% × 21%", "faltaram: renda até 1 SM × acima de 5 SM", H.accent6, "Apoio 1", 26);
  estatistica(s, 4.35, 5.55, 3.55, 1.2, "r = 0,81", "renda média × nota de MT, entre as UFs", H.accent1, "Apoio 2", 26);
  notas(s, "[0:50] Renda e escola. À esquerda, cada faixa de renda desloca toda a distribuição de Matemática para cima, de 459 a 687 de mediana, e a escola privada fica à frente dentro de todas as faixas. À direita, a vantagem da privada existe em todas as UFs, mas vai de 64 pontos em Roraima a 157 no Ceará. A renda também pesa na presença: entre os mais pobres, 44% faltam à prova, contra 21% acima de cinco salários mínimos.");

  // ================================================================ 6 · Parte 2: arquitetura
  pres.addSection({ title: "Parte 2" });
  s = pres.addSlide({ masterName: "CONTEUDO", sectionTitle: "Parte 2" });
  s.addText("Parte 2: do HDFS ao painel, em camadas", { placeholder: "title" });
  const caixas = [["Fontes", "INEP + IBGE\n10 edições", H.accent1], ["Bronze", "dados como vieram\nParquet no HDFS", "52627A"], ["Silver", "PySpark: limpo e tipado\nano × UF", K(H.accent3)], ["Gold", "esquema estrela\n5 dimensões", K(H.accent2)]];
  caixas.forEach(([t, d, cor], i) => {
    const x = 0.6 + i * 3.15;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.95, w: 2.65, h: 1.55, rectRadius: 0.12, fill: { color: cor }, line: { color: cor, width: 0 }, objectName: `${t} (caixa)` });
    s.addText([{ text: t, options: { bold: true, fontSize: 20, breakLine: true } }, { text: d, options: { fontSize: 14 } }], { x: x + 0.15, y: 2.0, w: 2.35, h: 1.45, color: C.background1, align: "center", valign: "middle", isTextBox: true, margin: 0, objectName: `${t} (texto)` });
    if (i < 3) s.addShape(pres.shapes.LINE, { x: x + 2.68, y: 2.72, w: 0.44, h: 0, line: { color: "52514E", width: 2.5, endArrowType: "triangle" }, objectName: `Seta ${i + 1}` });
  });
  // Gold → T → (Supabase | Atlas) → Painel
  s.addShape(pres.shapes.LINE, { x: 11.375, y: 3.5, w: 0, h: 0.35, line: { color: "52514E", width: 2.5 }, objectName: "Conector Gold (descida)" });
  s.addShape(pres.shapes.LINE, { x: 8.275, y: 3.85, w: 3.1, h: 0, line: { color: "52514E", width: 2.5 }, objectName: "Conector Gold (barra)" });
  [8.275, 11.375].forEach((cx, i) => s.addShape(pres.shapes.LINE, { x: cx, y: 3.85, w: 0, h: 0.35, line: { color: "52514E", width: 2.5, endArrowType: "triangle" }, objectName: `Seta Gold → banco ${i + 1}` }));
  const nuvem = [["Supabase", "PostgreSQL · modelo relacional", H.accent3, 6.85], ["MongoDB Atlas", "modelo de documentos", H.accent2, 9.95]];
  nuvem.forEach(([t, d, cor, x]) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 4.2, w: 2.8, h: 1.2, rectRadius: 0.12, fill: { color: C.background2 }, line: { color: cor, width: 3 }, objectName: `${t} (caixa)` });
    s.addText([{ text: t, options: { bold: true, fontSize: 18, breakLine: true } }, { text: d, options: { fontSize: 14 } }], { x: x + 0.1, y: 4.25, w: 2.6, h: 1.1, color: C.text1, align: "center", valign: "middle", isTextBox: true, margin: 0, objectName: `${t} (texto)` });
  });
  [8.25, 11.35].forEach((cx, i) => s.addShape(pres.shapes.LINE, { x: cx, y: 5.4, w: 0, h: 0.5, line: { color: "52514E", width: 2.5, endArrowType: "triangle" }, objectName: `Seta banco → painel ${i + 1}` }));
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 6.85, y: 5.9, w: 5.9, h: 0.95, rectRadius: 0.12, fill: { color: C.accent1 }, line: { color: C.accent1, width: 0 }, objectName: "Painel (caixa)" });
  s.addText([{ text: "Painel Streamlit", options: { bold: true, fontSize: 20, breakLine: true } }, { text: "seletor de fonte · filtros aplicados no banco", options: { fontSize: 14 } }], { x: 6.95, y: 5.92, w: 5.7, h: 0.9, color: C.background1, align: "center", valign: "middle", isTextBox: true, margin: 0, objectName: "Painel (texto)" });
  cartao(s, 0.6, 4.2, 5.9, 2.65, "Notas da arquitetura");
  s.addText([{ text: "Cluster em contêineres, numa máquina", options: { bold: true, breakLine: true } }, { text: "HDFS: 1 NameNode + 2 DataNodes, réplica 2", options: { bullet: true, breakLine: true } }, { text: "Spark: 2 workers de 3 núcleos", options: { bullet: true, breakLine: true } },
             { text: "Camada de serviço: dimensões completas, agregadas exatas e 1,5% da fato", options: { bullet: true } }],
    { x: 0.85, y: 4.3, w: 5.45, h: 2.45, fontSize: 16, color: C.text1, valign: "middle", paraSpaceAfter: 6, isTextBox: true, margin: 0, objectName: "Notas da arquitetura (texto)" });
  notas(s, "[1:10] A arquitetura segue o modelo medalhão. A Bronze guarda os dados exatamente como vieram, no HDFS. A Silver, em PySpark, aplica as regras de limpeza da Parte 1 e particiona por ano e UF. A Gold é um esquema estrela com cinco dimensões. Da Gold, publiquei um recorte nos dois bancos em nuvem, que o painel consulta. Tudo isso roda em contêineres numa só máquina: o cluster é de verdade, mas a rede entre os nós não é.");

  // ================================================================ 7 · validação e achado de 2015
  s = pres.addSlide({ masterName: "CONTEUDO", sectionTitle: "Parte 2" });
  s.addText("A Silver e a Gold reproduzem a Parte 1 e ainda acharam um erro na fonte", { placeholder: "title" });
  estatistica(s, 0.6, 1.95, 5.6, 1.5, "54.629.733", "inscrições: Bronze = Silver = Gold, ano a ano", H.accent1, "Linhas", 36);
  estatistica(s, 0.6, 3.6, 5.6, 1.5, "612 → 0", "métricas conferidas contra a Parte 1; divergências", H.accent3, "Validação", 36);
  estatistica(s, 0.6, 5.25, 5.6, 1.5, "0", "chaves estrangeiras órfãs nas 6 FKs do esquema estrela", H.accent6, "Integridade", 36);
  s.addText("Média da redação de 2015 (pontos)", { x: 6.7, y: 1.95, w: 6.0, h: 0.4, fontSize: 18, bold: true, color: C.text1, isTextBox: true, margin: 0, objectName: "Título do gráfico 2015" });
  s.addChart(pres.charts.BAR, [{ name: "Média", labels: ["Sem tratar a falta", "Tratada"], values: [388.3, 534.5] }],
    { x: 6.7, y: 2.4, w: 6.0, h: 3.2, barDir: "col", chartColors: ["EB6834", "1BAF7A"], barGapWidthPct: 60, showLegend: false, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0",
      valAxisMinVal: 0, valAxisMaxVal: 700, valAxisHidden: true, ...EIXO, valGridLine: { style: "none" }, dataLabelFontSize: 16, catAxisLabelFontSize: 14 });
  s.addText("Em 2015 o INEP codificou quem faltou como redação “em branco” com nota 0 (2,1 mi de linhas), o que derrubaria a média. Foi o ajuste de maior efeito entre os dados novos.", { x: 6.7, y: 5.75, w: 6.0, h: 1.1, fontSize: 14, color: C.text1, isTextBox: true, margin: 0, valign: "top", objectName: "Explicação de 2015" });
  notas(s, "[1:00] Antes de confiar em qualquer resultado, validei. A Silver em Spark foi comparada com a da Parte 1 em 612 métricas, entre linhas, nulos por coluna, somas e médias: zero divergências. A Gold não tem nenhuma chave órfã. E a validação ainda achou um problema nos dados novos de 2015: o INEP registrou quem faltou como redação em branco com nota zero. Sem tratar, a média de redação de 2015 seria 388; tratada, é 534.");

  // ================================================================ 8 · camada de serviço
  s = pres.addSlide({ masterName: "CONTEUDO", sectionTitle: "Parte 2" });
  s.addText("Servir em nuvem: o mesmo recorte de 822 mil inscrições em dois modelos", { placeholder: "title" });
  const col = [["Supabase · PostgreSQL", H.accent3, 0.6, [["Modelo", "estrela normalizada, PK/FK, 9 índices"], ["Espaço", "149,5 MB"], ["Carga", "36 segundos"], ["Consultas", "as 10, com o mesmo SQL do Spark"]]],
               ["MongoDB Atlas · documentos", H.accent2, 6.75, [["Modelo", "1 coleção desnormalizada, perfil referenciado"], ["Espaço", "287 MB + 38 MB de índices"], ["Carga", "cerca de 14 minutos"], ["Consultas", "as 10, reescritas como pipelines"]]]];
  col.forEach(([t, cor, x, linhas]) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.95, w: 5.95, h: 0.7, rectRadius: 0.1, fill: { color: K(cor) }, line: { color: K(cor), width: 0 }, objectName: `${t} (cabeçalho)` });
    s.addText(t, { x: x + 0.25, y: 1.95, w: 5.5, h: 0.7, fontSize: 20, bold: true, color: C.background1, valign: "middle", isTextBox: true, margin: 0, objectName: `${t} (título)` });
    linhas.forEach(([k, v], i) => {
      const y = 2.8 + i * 0.78;
      cartao(s, x, y, 5.95, 0.68, `${t} · ${k}`);
      s.addText([{ text: k + "   ", options: { bold: true } }, { text: v }], { x: x + 0.25, y, w: 5.5, h: 0.68, fontSize: 16, color: C.text1, valign: "middle", isTextBox: true, margin: 0, objectName: `${t} · ${k} (texto)` });
    });
  });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.6, y: 6.05, w: 12.1, h: 0.85, rectRadius: 0.1, fill: { color: C.text2 }, line: { color: C.text2, width: 0 }, objectName: "Alerta da cota (cartão)" });
  s.addText([{ text: "A cota do Atlas gratuito (512 MB) conta os dados sem compressão: ", options: { bold: true } }, { text: "documentos de 811 bytes estouraram o limite; com chaves curtas, 344 bytes."}], { x: 0.85, y: 6.05, w: 11.6, h: 0.85, fontSize: 16, color: C.background1, valign: "middle", isTextBox: true, margin: 0, objectName: "Alerta da cota (texto)" });
  notas(s, "[1:10] O recorte é uma amostra estratificada de 1,5% da fato, mais as dimensões completas e as agregadas exatas, igual nos dois bancos. No Supabase, a estrela foi para o PostgreSQL com chaves e índices: 149 megas e 36 segundos de carga. No Atlas, desenhei documentos desnormalizados. Uma surpresa: a cota do plano gratuito conta os dados sem compressão, e minha primeira carga foi interrompida. Medi três formatos de documento antes de recarregar e usei chaves curtas. As 10 consultas rodam nos dois e dão resultado idêntico.");

  // ================================================================ 9 · distribuído compensa?
  pres.addSection({ title: "Desempenho" });
  s = pres.addSlide({ masterName: "CONTEUDO", sectionTitle: "Desempenho" });
  s.addText("O distribuído compensa contra o pandas, mas não contra o DuckDB", { placeholder: "title" });
  s.addText("Pipeline largo (75 colunas de texto): tempo × linhas", { x: 0.6, y: 1.85, w: 7.4, h: 0.4, fontSize: 16, bold: true, color: C.text1, isTextBox: true, margin: 0, objectName: "Título do gráfico E5" });
  s.addChart(pres.charts.LINE, [
    { name: "pandas (falha de memória a partir de 3,4 mi)", labels: D.e5.rotulos, values: D.e5.series.pandas },
    { name: "DuckDB", labels: D.e5.rotulos, values: D.e5.series.duckdb },
    { name: "PySpark", labels: D.e5.rotulos, values: D.e5.series.pyspark_cluster }],
    { x: 0.6, y: 2.25, w: 7.4, h: 4.5, chartColors: ["EB6834", "1BAF7A", "2A78D6"], lineSize: 3, lineDataSymbolSize: 10, valAxisLogScaleBase: 10, valAxisMinVal: 0.1, valAxisMaxVal: 100,
      showLegend: true, legendPos: "b", showValAxisTitle: true, valAxisTitle: "tempo (s, escala log)", showCatAxisTitle: true, catAxisTitle: "linhas processadas", valAxisTitleFontSize: 12, catAxisTitleFontSize: 12, valAxisTitleColor: "52514E", catAxisTitleColor: "52514E",
      valAxisLabelFormatCode: "0.0", ...EIXO, catGridLine: { style: "none" } });
  s.addText("Speedup do Spark por executores", { x: 8.4, y: 1.85, w: 4.4, h: 0.4, fontSize: 16, bold: true, color: C.text1, isTextBox: true, margin: 0, objectName: "Título do gráfico E2" });
  s.addChart(pres.charts.BAR, [{ name: "Speedup", labels: D.e2.n.map(String), values: D.e2.speedup }],
    { x: 8.4, y: 2.25, w: 4.4, h: 3.1, barDir: "col", chartColors: ["2A78D6"], barGapWidthPct: 50, showLegend: false, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0\"×\"", valAxisMinVal: 0, valAxisMaxVal: 3, valAxisHidden: true,
      showCatAxisTitle: true, catAxisTitle: "executores de 1 núcleo", catAxisTitleFontSize: 12, catAxisTitleColor: "52514E", ...EIXO, valGridLine: { style: "none" } });
  estatistica(s, 8.4, 5.45, 4.4, 1.3, "6,7×", "DuckDB mais rápido que o Spark, com 5,8× menos CPU (50,3 mi)", H.accent3, "Duelo", 30);
  notas(s, "[1:20] Aqui está a pergunta central. No pipeline mais pesado, que gera um hash de 75 colunas de texto, o pandas falha por memória já a partir de 3,4 milhões de linhas. Quem fecha o trabalho é o Spark ou o DuckDB, e numa máquina só o DuckDB ganha: 8 segundos contra 56, com menos CPU. O Spark paga custos de coordenação que só se justificam com mais de uma máquina. E o speedup do Spark para em 2,4 vezes com 4 executores: em um computador único, eles disputam os mesmos processadores. Atenção: isso não mede um cluster real.");

  // ================================================================ 10 · formato e camada
  s = pres.addSlide({ masterName: "CONTEUDO", sectionTitle: "Desempenho" });
  s.addText("Parquet é 14× menor que o CSV; a tabela agregada responde 6,5× mais rápido que a Silver", { placeholder: "title" });
  s.addText("Espaço em disco por formato (MB)", { x: 0.6, y: 1.85, w: 5.8, h: 0.4, fontSize: 16, bold: true, color: C.text1, isTextBox: true, margin: 0, objectName: "Título do gráfico E3" });
  s.addChart(pres.charts.BAR, [{ name: "MB", labels: D.e3.rotulos, values: D.e3.mb }],
    { x: 0.6, y: 2.25, w: 5.8, h: 4.5, barDir: "bar", chartColors: ["2A78D6"], barGapWidthPct: 45, showLegend: false, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", valAxisMinVal: 0, valAxisMaxVal: 600, valAxisHidden: true, catAxisOrientation: "maxMin",
      ...EIXO, valGridLine: { style: "none" } });
  s.addText("Tempo da consulta por camada (s), Spark SQL", { x: 6.9, y: 1.85, w: 5.9, h: 0.4, fontSize: 16, bold: true, color: C.text1, isTextBox: true, margin: 0, objectName: "Título do gráfico E4" });
  s.addChart(pres.charts.BAR, [
    { name: "Silver (plana)", labels: D.e4.rotulos, values: D.e4.silver },
    { name: "Gold: estrela", labels: D.e4.rotulos, values: D.e4.estrela },
    { name: "Gold: agregada", labels: D.e4.rotulos, values: D.e4.agregada }],
    { x: 6.9, y: 2.25, w: 5.9, h: 4.5, barDir: "col", chartColors: ["2A78D6", "EB6834", "1BAF7A"], barGapWidthPct: 40, showLegend: true, legendPos: "b", showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00", valAxisMinVal: 0, valAxisMaxVal: 2.4,
      valAxisHidden: true, ...EIXO, valGridLine: { style: "none" }, dataLabelFontSize: 11, catAxisLabelFontSize: 11 });
  notas(s, "[1:00] Duas decisões baratas e de grande retorno. À esquerda, o formato: o Parquet com zstd ocupa 34 megas contra 468 do CSV, e responde sete vezes mais rápido; o CSV comprimido com gzip até perde para o CSV puro, porque não é divisível. À direita, as camadas: o esquema estrela venceu a Silver em duas de três consultas, mas o ganho de verdade vem da tabela agregada, que responde em 0,06 segundo. É isso que alimenta o painel.");

  // ================================================================ 11 · Supabase × Atlas
  s = pres.addSlide({ masterName: "CONTEUDO", sectionTitle: "Desempenho" });
  s.addText("Para servir, o PostgreSQL empata nas agregadas e é ~5× mais rápido nas varreduras", { placeholder: "title" });
  s.addText("Tempo ponta a ponta por tipo de consulta (ms, média das medianas)", { x: 0.6, y: 1.85, w: 8.3, h: 0.4, fontSize: 16, bold: true, color: C.text1, isTextBox: true, margin: 0, objectName: "Título do gráfico E10-E12" });
  s.addChart(pres.charts.BAR, [
    { name: "Spark SQL", labels: D.nuvem.rotulos, values: D.nuvem.spark_sql },
    { name: "Supabase (PostgreSQL)", labels: D.nuvem.rotulos, values: D.nuvem.supabase },
    { name: "MongoDB Atlas", labels: D.nuvem.rotulos, values: D.nuvem.mongodb_atlas }],
    { x: 0.6, y: 2.25, w: 8.3, h: 4.5, barDir: "col", chartColors: ["2A78D6", "1BAF7A", "EB6834"], barGapWidthPct: 40, showLegend: true, legendPos: "b", showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "#,##0", valAxisMinVal: 0, valAxisMaxVal: 1300, valAxisHidden: true,
      ...EIXO, valGridLine: { style: "none" } });
  estatistica(s, 9.3, 1.95, 3.45, 1.5, "≈ 23 ms", "de latência de rede, igual nos dois", H.accent6, "Rede", 30);
  estatistica(s, 9.3, 3.6, 3.45, 1.5, "1,6×", "PostgreSQL nas seletivas (1 ano)", H.accent3, "Seletivas", 30);
  estatistica(s, 9.3, 5.25, 3.45, 1.5, "4,8–6,4×", "PostgreSQL nas varreduras", H.accent3, "Varreduras", 30);
  notas(s, "[1:10] Mesmo recorte, mesmas consultas, repetições intercaladas entre os dois bancos. Nas agregadas, que são o que o painel mais usa, os dois empatam: o servidor gasta cerca de um milissegundo, e o tempo medido é a latência de rede, uns 23 ms. Nas consultas seletivas, por um ano, o PostgreSQL é 1,6 vez mais rápido. Nas varreduras da tabela inteira, de 4,8 a 6,4 vezes. Ressalva: o plano gratuito do Atlas divide CPU, o que pode penalizá-lo mais que a um cluster dedicado.");

  // ================================================================ 12 · painel
  pres.addSection({ title: "Painel" });
  s = pres.addSlide({ masterName: "CONTEUDO", sectionTitle: "Painel" });
  s.addText("O painel: mesma interface, duas fontes, números idênticos", { placeholder: "title" });
  s.addImage({ path: path.join(__dirname, "painel_mapa_ranking.png"), x: 0.6, y: 1.9, w: 6.7, h: 6.7 / 1.36, altText: "Painel Streamlit: mapa de inscritos por 100 mil habitantes e ranking de Matemática por UF", objectName: "Captura do painel" });
  const itens = [["FaDatabase", "Seletor de fonte: Supabase ou Atlas"], ["FaFilter", "4 filtros aplicados dentro da consulta"], ["FaChartBar", "3 abas: indicadores, análises e mapa, desempenho"], ["FaClock", "Fonte e tempo de cada consulta, com cache"], ["FaLock", "Credenciais em st.secrets; usuário só leitura"]];
  for (let i = 0; i < itens.length; i++) {
    const y = 1.95 + i * 0.88;
    await circuloIcone(s, 7.7, y, 0.62, itens[i][0], H.accent1, `Requisito ${i + 1}`);
    s.addText(itens[i][1], { x: 8.5, y, w: 4.3, h: 0.62, fontSize: 16, color: C.text1, valign: "middle", isTextBox: true, margin: 0, objectName: `Requisito ${i + 1} (texto)` });
  }
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 7.7, y: 6.4, w: 5.05, h: 0.6, rectRadius: 0.1, fill: { color: K(H.accent3) }, line: { color: K(H.accent3), width: 0 }, objectName: "Teste (cartão)" });
  s.addText("11 de 11 combinações de filtros: Supabase = Atlas", { x: 7.8, y: 6.4, w: 4.85, h: 0.6, fontSize: 16, bold: true, color: C.background1, valign: "middle", isTextBox: true, margin: 0, objectName: "Teste (texto)" });
  notas(s, "[2:00] DEMONSTRAÇÃO AO VIVO. (1) Abrir o painel na aba Visão geral e mostrar os cinco indicadores de 2024. (2) Ir à aba Análises, mostrar o mapa do Amapá contra Santa Catarina. (3) Trocar a fonte na barra lateral de Supabase para Atlas: os números não mudam, mas o rodapé do gráfico mostra a nova fonte e o tempo. (4) Filtrar a região Sul e o período 2019–2022 e mostrar que a consulta é refeita no banco. (5) Abrir a aba Desempenho. PLANO B: capturas de tela em reports/figuras/p2_painel_*.png. Lembrete: o Supabase gratuito pausa após 7 dias sem uso, então acessar o painel na véspera.");

  // ================================================================ 13 · recomendação (escuro)
  s = pres.addSlide({ masterName: "CONTEUDO_ESCURO", sectionTitle: "Painel" });
  s.addText("Recomendação: processar, modelar e servir com o que cabe no problema", { placeholder: "title" });
  const rec = [["FaRocket", "Processar", "Parquet + DuckDB em uma máquina. Spark só quando os dados passarem dela.", "8,3 s × 55,9 s", H.accent3],
               ["FaLayerGroup", "Modelar", "Esquema estrela, com as agregadas do painel materializadas.", "6,5× mais rápida", H.accent1],
               ["FaCloud", "Servir", "Supabase (PostgreSQL). MongoDB só para acesso por documento.", "4,8–6,4× nas varreduras", H.accent2]];
  for (let i = 0; i < 3; i++) {
    const [ic, t, d, ev, cor] = rec[i]; const x = 0.6 + i * 4.15;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.95, w: 3.9, h: 4.75, rectRadius: 0.12, fill: { color: C.background1, transparency: 90 }, line: { color: C.background1, width: 0, transparency: 100 }, objectName: `${t} (cartão)` });
    await circuloIcone(s, x + 0.3, 2.2, 0.85, ic, K(cor), t);
    s.addText(t, { x: x + 0.3, y: 3.25, w: 3.3, h: 0.5, fontSize: 24, bold: true, color: C.background1, fontFace: "Cambria", isTextBox: true, margin: 0, objectName: `${t} (título)` });
    s.addText(d, { x: x + 0.3, y: 3.8, w: 3.3, h: 1.6, fontSize: 16, color: C.background2, isTextBox: true, margin: 0, valign: "top", objectName: `${t} (texto)` });
    s.addText(ev, { x: x + 0.3, y: 5.5, w: 3.3, h: 1.05, fontSize: 24, bold: true, color: cor, fontFace: "Cambria", isTextBox: true, margin: 0, valign: "top", objectName: `${t} (evidência)` });
  }
  notas(s, "[0:50] A recomendação, com a evidência de cada uma. Processar: Parquet com DuckDB resolve numa máquina o que o Spark levaria seis vezes mais; o Spark entra quando os dados ou o número de máquinas justificarem. Modelar: esquema estrela, mas o ganho mensurável está nas agregadas que o painel consome. Servir: Supabase, com o mesmo SQL e de quatro a seis vezes mais rápido nas varreduras. O MongoDB faria sentido se o acesso fosse por documento inteiro, não analítico.");

  // ================================================================ 14 · limitações e próximos passos
  s = pres.addSlide({ masterName: "CONTEUDO", sectionTitle: "Painel" });
  s.addText("Limitações e próximos passos", { placeholder: "title" });
  const lim = [["Um único computador", "o ganho de um cluster real não foi medido; o speedup reflete só CPU"], ["Recorte de 1,5%", "consultas sobre a fato são estimativas; as agregadas são exatas"], ["Planos gratuitos", "CPU compartilhada, limites de 500 e 512 MB, um cliente e uma região"], ["Dados", "2024 sem vínculo entre perfil e nota; efeito de seleção entre edições"]];
  const prox = [["Cluster multi-nó", "repetir E1 a E5 com nós de verdade"], ["Efeito de seleção", "reponderar as edições pelo perfil de 2019"], ["Sul em 2024", "39,7% de absenteísmo: testar a hipótese das enchentes no RS"], ["Modelar a nota", "regressão multinível: candidato, município, UF"]];
  [["Limitações", lim, 0.6, H.accent2], ["Próximos passos", prox, 6.75, H.accent3]].forEach(([t, itens2, x, cor]) => {
    s.addText(t, { x, y: 1.9, w: 5.95, h: 0.5, fontSize: 24, bold: true, color: K(cor), fontFace: "Cambria", isTextBox: true, margin: 0, objectName: `${t} (título)` });
    itens2.forEach(([a, b], i) => {
      const y = 2.55 + i * 1.12;
      cartao(s, x, y, 5.95, 1.0, `${t} ${i + 1}`);
      s.addText([{ text: a, options: { bold: true, breakLine: true } }, { text: b }], { x: x + 0.25, y: y + 0.05, w: 5.5, h: 0.9, fontSize: 16, color: C.text1, valign: "middle", isTextBox: true, margin: 0, objectName: `${t} ${i + 1} (texto)` });
    });
  });
  notas(s, "[0:50] Para terminar, o que este trabalho não prova. O experimento rodou em um único computador, então o ganho de escalabilidade horizontal de um cluster real continua em aberto. O recorte de 1,5% torna estimativas as consultas sobre a fato. E os planos gratuitos compartilham recursos. Nos próximos passos, o mais interessante é repetir os testes com nós de verdade, e investigar por que o Sul teve 39,7% de absenteísmo em 2024. Obrigado; ficam as perguntas.");

  const saida = path.join(__dirname, "ENEM_Big_Data_Partes_1_e_2.pptx");
  await pres.writeFile({ fileName: saida });
  // pontos ausentes saem como <c:v></c:v> (vazio); em OOXML basta omitir o ponto, e o PowerPoint pode tentar "reparar" o vazio
  const JSZip = require("jszip");
  const zip = await JSZip.loadAsync(fs.readFileSync(saida));
  let removidos = 0;
  for (const nome of Object.keys(zip.files).filter((n) => /^ppt\/charts\/chart\d+\.xml$/.test(n))) {
    const xml = await zip.file(nome).async("string");
    const limpo = xml.replace(/<c:pt idx="\d+"><c:v><\/c:v><\/c:pt>/g, () => { removidos++; return ""; });
    if (limpo !== xml) zip.file(nome, limpo);
  }
  fs.writeFileSync(saida, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
  console.log("pontos vazios removidos dos gráficos:", removidos);
  await applyTheme(saida, THEME);
  console.log("gerado:", saida);
})();
