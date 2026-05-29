"""
Gerador do Termo de Autorização de Uso de Imagem — Golden Feet The Ltda
PDF em formato A4, escrito em Python puro (sem bibliotecas externas).
"""

import struct
import zlib
import os

# ---------------------------------------------------------------------------
# Helpers de baixo nível para construção de PDF
# ---------------------------------------------------------------------------

class PDFWriter:
    def __init__(self):
        self.objects = []      # list of (offset, content_bytes)
        self.offsets = []
        self.buf = b""

    def add_object(self, content: str) -> int:
        """Adiciona um objeto PDF e retorna seu número (1-based)."""
        num = len(self.objects) + 1
        self.objects.append(content.encode("latin-1", errors="replace"))
        return num

    def build(self, root_num: int) -> bytes:
        out = b"%PDF-1.4\n"
        offsets = []
        for i, obj_content in enumerate(self.objects):
            offsets.append(len(out))
            num = i + 1
            out += f"{num} 0 obj\n".encode()
            out += obj_content
            out += b"\nendobj\n"
        xref_offset = len(out)
        count = len(self.objects) + 1
        out += f"xref\n0 {count}\n".encode()
        out += b"0000000000 65535 f \n"
        for off in offsets:
            out += f"{off:010d} 00000 n \n".encode()
        out += (
            f"trailer\n<< /Size {count} /Root {root_num} 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode()
        return out


# ---------------------------------------------------------------------------
# Construção do documento
# ---------------------------------------------------------------------------

def pt(mm: float) -> float:
    """Milímetros para pontos PDF (1 pt = 1/72 in; 1 in = 25.4 mm)."""
    return mm * 72 / 25.4


# Dimensões A4
PAGE_W = pt(210)
PAGE_H = pt(297)

# Margens
ML = pt(25)   # left
MR = pt(20)   # right
MT = pt(20)   # top
MB = pt(20)   # bottom
TW = PAGE_W - ML - MR   # text width


# ---------------------------------------------------------------------------
# Fonte embutida (Helvetica / Helvetica-Bold — nativas do PDF)
# ---------------------------------------------------------------------------

def make_document():
    w = PDFWriter()

    # --- Fonte regular
    f_reg = w.add_object(
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
        "/Encoding /WinAnsiEncoding >>"
    )
    # --- Fonte bold
    f_bold = w.add_object(
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold "
        "/Encoding /WinAnsiEncoding >>"
    )

    # Vamos acumular todas as páginas
    page_nums = []

    # Construtor de páginas
    def new_page(stream_content: str) -> int:
        encoded = stream_content.encode("latin-1", errors="replace")
        slen = len(encoded)
        stream_num = w.add_object(
            f"<< /Length {slen} >>\nstream\n" + stream_content + "\nendstream"
        )
        page_num = w.add_object(
            f"<< /Type /Page /MediaBox [0 0 {PAGE_W:.2f} {PAGE_H:.2f}] "
            f"/Resources << /Font << /F1 {f_reg} 0 R /F2 {f_bold} 0 R >> >> "
            f"/Contents {stream_num} 0 R >>"
        )
        page_nums.append(page_num)
        return page_num

    # -----------------------------------------------------------------------
    # Construção do conteúdo
    # -----------------------------------------------------------------------

    FONT_REG  = "F1"
    FONT_BOLD = "F2"
    FS_BODY   = 10.5
    FS_SMALL  = 9
    FS_TITLE  = 13.5
    FS_SECTION = 10.5
    LINE_H    = FS_BODY * 1.55

    def enc(text: str) -> str:
        """Converte string para sequência de escape PDF (WinAnsi)."""
        out = []
        for ch in text:
            code = ord(ch)
            # Mapeamento básico Latin-1 / WinAnsi para caracteres comuns PT-BR
            mapping = {
                'ã': '\xe3', 'Ã': '\xc3',
                'â': '\xe2', 'Â': '\xc2',
                'á': '\xe1', 'Á': '\xc1',
                'à': '\xe0', 'À': '\xc0',
                'ä': '\xe4', 'Ä': '\xc4',
                'é': '\xe9', 'É': '\xc9',
                'ê': '\xea', 'Ê': '\xca',
                'í': '\xed', 'Í': '\xcd',
                'ó': '\xf3', 'Ó': '\xd3',
                'ô': '\xf4', 'Ô': '\xd4',
                'õ': '\xf5', 'Õ': '\xd5',
                'ú': '\xfa', 'Ú': '\xda',
                'ü': '\xfc', 'Ü': '\xdc',
                'ç': '\xe7', 'Ç': '\xc7',
                'ñ': '\xf1', 'Ñ': '\xd1',
                '—': '-', '–': '-',
                '“': '"', '”': '"',
                '‘': "'", '’': "'",
            }
            if ch in mapping:
                out.append(mapping[ch])
            elif code < 256:
                out.append(ch)
            else:
                out.append('?')
        result = ''.join(out)
        result = result.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
        return result

    # -----------------------------------------------------------------------
    # Motor de layout: quebra de linha automática + paginação
    # -----------------------------------------------------------------------

    class Renderer:
        def __init__(self):
            self.pages = []          # lista de strings (streams)
            self.cur_stream = []     # linhas do stream atual
            self.y = PAGE_H - MT     # cursor Y (de cima para baixo)
            self.left = ML
            self.width = TW
            self._start_page()

        def _start_page(self):
            self.cur_stream = []
            self.y = PAGE_H - MT

        def _finish_page(self):
            self.pages.append("\n".join(self.cur_stream))

        def _check_page(self, needed: float = 0):
            if self.y - needed < MB + 20:
                self._finish_page()
                self._start_page()

        def _raw(self, cmd: str):
            self.cur_stream.append(cmd)

        # Cálculo de largura de texto (aproximado para Helvetica)
        def _str_width(self, text: str, size: float) -> float:
            avg = 0.55
            return len(text) * size * avg

        def _wrap(self, text: str, size: float, max_w: float, indent: float = 0) -> list:
            """Quebra texto em linhas que cabem em max_w."""
            words = text.split()
            lines = []
            cur = []
            cur_w = indent
            for word in words:
                ww = self._str_width(word + ' ', size)
                if cur and cur_w + ww > max_w:
                    lines.append(' '.join(cur))
                    cur = [word]
                    cur_w = self._str_width(word + ' ', size)
                else:
                    cur.append(word)
                    cur_w += ww
            if cur:
                lines.append(' '.join(cur))
            return lines if lines else ['']

        # --- Primitivas de desenho ---

        def hline(self, x: float, width: float, lw: float = 0.5):
            self._raw(f"{lw} w {x:.2f} {self.y:.2f} m {x+width:.2f} {self.y:.2f} l S")

        def text_at(self, x: float, y: float, text: str, font: str, size: float,
                    color=(0,0,0)):
            r, g, b = color
            self._raw(
                f"BT /{font} {size:.1f} Tf {r:.2f} {g:.2f} {b:.2f} rg "
                f"{x:.2f} {y:.2f} Td ({enc(text)}) Tj ET"
            )

        def move_down(self, h: float):
            self.y -= h

        # --- Blocos de conteúdo ---

        def spacer(self, h: float = 6):
            self._check_page(h)
            self.move_down(h)

        def paragraph(self, text: str, font: str = FONT_REG, size: float = FS_BODY,
                       indent: float = 0, line_h: float = None, color=(0,0,0)):
            lh = line_h or (size * 1.55)
            lines = self._wrap(text, size, self.width - indent)
            for line in lines:
                self._check_page(lh)
                self.text_at(self.left + indent, self.y - size, line, font, size, color)
                self.move_down(lh)

        def bold_paragraph(self, text: str, size: float = FS_BODY,
                            indent: float = 0, color=(0,0,0)):
            self.paragraph(text, FONT_BOLD, size, indent, color=color)

        def section_title(self, text: str):
            """Cabeçalho de seção com linha abaixo."""
            self._check_page(30)
            self.spacer(4)
            # Texto em bold
            self.text_at(self.left, self.y - FS_SECTION, text, FONT_BOLD, FS_SECTION)
            self.move_down(FS_SECTION + 2)
            # Linha
            self.hline(self.left, self.width, 0.8)
            self.move_down(5)

        def field_line(self, label: str, width: float = None, x_offset: float = 0):
            """Campo com label e linha de preenchimento."""
            w = width or self.width
            self._check_page(25)
            lw = self._str_width(label, FS_SMALL)
            self.text_at(self.left + x_offset, self.y - FS_SMALL, label, FONT_BOLD, FS_SMALL)
            # Linha de preenchimento logo abaixo
            line_y = self.y - FS_SMALL - 5
            self._raw(
                f"0.4 w {self.left + x_offset:.2f} {line_y:.2f} m "
                f"{self.left + x_offset + w:.2f} {line_y:.2f} l S"
            )
            self.move_down(FS_SMALL + 10)

        def two_fields(self, label1: str, label2: str):
            half = (self.width - 10) / 2
            self.field_line(label1, half)
            self.y += FS_SMALL + 10  # voltar para mesma linha
            self.field_line(label2, half, x_offset=half + 10)
            self.move_down(FS_SMALL + 10)

        def three_fields(self, l1: str, l2: str, l3: str):
            third = (self.width - 16) / 3
            self.field_line(l1, third)
            self.y += FS_SMALL + 10
            self.field_line(l2, third, x_offset=third + 8)
            self.y += FS_SMALL + 10
            self.field_line(l3, third, x_offset=(third + 8) * 2)
            self.move_down(FS_SMALL + 10)

        def numbered_item(self, num: int, text: str):
            label = f"{num}. "
            indent = self._str_width(label, FS_BODY)
            lh = FS_BODY * 1.55
            lines = self._wrap(text, FS_BODY, self.width - indent)
            for i, line in enumerate(lines):
                self._check_page(lh)
                prefix = label if i == 0 else ""
                x_off = 0 if i == 0 else indent
                self.text_at(self.left + x_off, self.y - FS_BODY,
                              prefix + line, FONT_REG, FS_BODY)
                self.move_down(lh)
            self.move_down(2)

        def sig_block(self, x: float, label: str, sub1: str = "", sub2: str = "", sub3: str = ""):
            """Bloco de assinatura."""
            line_y = self.y
            self._raw(
                f"0.6 w {x:.2f} {line_y:.2f} m "
                f"{x + pt(80):.2f} {line_y:.2f} l S"
            )
            ty = line_y - FS_SMALL - 2
            self.text_at(x, ty, label, FONT_BOLD, FS_SMALL)
            if sub1:
                ty -= FS_SMALL + 1
                self.text_at(x, ty, sub1, FONT_REG, FS_SMALL - 1)
            if sub2:
                ty -= FS_SMALL
                self.text_at(x, ty, sub2, FONT_REG, FS_SMALL - 1)
            if sub3:
                ty -= FS_SMALL
                self.text_at(x, ty, sub3, FONT_REG, FS_SMALL - 1)

        def finish(self):
            self._finish_page()
            return self.pages

    # -----------------------------------------------------------------------
    # Montar conteúdo do documento
    # -----------------------------------------------------------------------

    r = Renderer()

    # === CABEÇALHO ===
    # Linha superior
    r.hline(ML, TW, 1.5)
    r.move_down(6)

    r.text_at(ML, r.y - FS_TITLE - 2, "GOLDEN FEET THE LTDA", FONT_BOLD, FS_TITLE)
    r.move_down(FS_TITLE + 4)
    r.text_at(ML, r.y - FS_SMALL, "CNPJ n\xba 53.882.729/0001-03", FONT_REG, FS_SMALL)
    r.move_down(FS_SMALL + 3)
    r.text_at(ML, r.y - FS_SMALL,
              "R. Visconde da Parna\xedba, n\xba 814 – Bairro Horto – Teresina/PI – CEP 64052-825",
              FONT_REG, FS_SMALL)
    r.move_down(FS_SMALL + 6)
    r.hline(ML, TW, 1.5)
    r.move_down(10)

    # Título principal
    titulo = "TERMO DE AUTORIZACAO DE USO DE IMAGEM"
    tw = r._str_width(titulo, 14)
    cx = ML + (TW - tw) / 2
    r.text_at(cx, r.y - 14, titulo, FONT_BOLD, 14)
    r.move_down(14 + 4)

    subtitulo = "Colaborador / Funcionario"
    sw = r._str_width(subtitulo, FS_SMALL)
    cx2 = ML + (TW - sw) / 2
    r.text_at(cx2, r.y - FS_SMALL, subtitulo, FONT_REG, FS_SMALL,
              color=(0.35, 0.35, 0.35))
    r.move_down(FS_SMALL + 10)

    # === SEÇÃO I — PARTES ===
    r.section_title("I - IDENTIFICACAO DAS PARTES")

    r.bold_paragraph("CONTRATANTE (Empresa):")
    r.spacer(2)

    # Box com dados da empresa
    box_y_top = r.y
    empresa_lines = [
        "GOLDEN FEET THE LTDA, inscrita no CNPJ sob n\xba 53.882.729/0001-03,",
        "com sede na Rua Visconde da Parna\xedba, n\xba 814, Bairro Horto, Teresina - PI,",
        "CEP 64052-825, doravante denominada simplesmente CONTRATANTE.",
    ]
    for line in empresa_lines:
        r.text_at(ML + 6, r.y - FS_BODY, line, FONT_REG, FS_BODY)
        r.move_down(FS_BODY * 1.5)
    box_y_bot = r.y + 2
    # Retângulo em volta
    bh = box_y_top - box_y_bot + 4
    r._raw(
        f"0.4 w {ML:.2f} {box_y_bot:.2f} {TW:.2f} {bh:.2f} re S"
    )
    r.spacer(6)

    r.bold_paragraph("AUTORIZANTE (Funcionario):")
    r.spacer(4)

    r.field_line("Nome Completo:")
    r.two_fields("CPF:", "RG:")
    r.two_fields("Orgao Expedidor:", "Data de Nascimento:")
    r.two_fields("Cargo / Funcao:", "Data de Admissao:")
    r.field_line("Endereco Residencial:")
    r.three_fields("Cidade:", "Estado:", "CEP:")
    r.field_line("Telefone / Celular:")

    # === SEÇÃO II — OBJETO ===
    r.section_title("II - OBJETO DA AUTORIZACAO")
    r.paragraph(
        "Pelo presente instrumento, o(a) AUTORIZANTE autoriza, de forma livre, "
        "espontanea e gratuita, a CONTRATANTE a captar, utilizar, reproduzir, publicar, "
        "divulgar e veicular a sua imagem - incluindo fotografias, videos, gravacoes em "
        "audio e video, transmissoes ao vivo e qualquer outro tipo de registro visual ou "
        "audiovisual -, obtidos em decorrencia de suas atividades profissionais, "
        "treinamentos, eventos, acoes promocionais e demais situacoes relacionadas ao "
        "ambiente de trabalho da GOLDEN FEET THE LTDA."
    )

    # === SEÇÃO III — FINALIDADE ===
    r.section_title("III - FINALIDADE DE USO")
    r.paragraph("A presente autorizacao abrange, sem limitacao, as seguintes finalidades:")
    r.spacer(2)
    items = [
        "Material institucional e de apresentacao da empresa (portfolio, site, intranet);",
        "Campanhas publicitarias, propagandas e pecas de marketing digital e fisico;",
        "Redes sociais oficiais da empresa (Instagram, Facebook, TikTok, YouTube, LinkedIn, entre outras);",
        "Materiais impressos, como cartazes, folders, banners, revistas e catalogos;",
        "Treinamentos internos, apresentacoes corporativas e relatorios de atividade;",
        "Quaisquer outras midias e suportes de comunicacao, digitais ou fisicos, utilizados pela CONTRATANTE.",
    ]
    for i, item in enumerate(items, 1):
        r.numbered_item(i, item)

    # === SEÇÃO IV — ABRANGÊNCIA ===
    r.section_title("IV - ABRANGENCIA E TERRITORIO")
    r.paragraph(
        "A autorizacao e concedida em carater NACIONAL E INTERNACIONAL, sem limitacao de "
        "territorio, e sem restricao quanto ao numero de reproducoes ou veiculacoes, podendo "
        "ser exercida durante a vigencia do contrato de trabalho e, quando se tratar de "
        "material ja produzido, por prazo razoavel apos o encerramento do vinculo empregaticio "
        "para fins de acervo historico e institucional da empresa."
    )

    # === SEÇÃO V — REMUNERAÇÃO ===
    r.section_title("V - REMUNERACAO")
    r.paragraph(
        "A presente autorizacao e concedida a titulo GRATUITO, nao ensejando qualquer "
        "remuneracao, indenizacao ou ressarcimento ao(a) AUTORIZANTE em decorrencia do "
        "uso de sua imagem, nos termos e limites estabelecidos neste instrumento."
    )

    # === SEÇÃO VI — LIMITES ===
    r.section_title("VI - LIMITES E RESTRICOES")
    r.paragraph("A CONTRATANTE se compromete a:")
    r.spacer(2)
    limites = [
        "Nao utilizar a imagem do(a) AUTORIZANTE de forma que o(a) exponha de maneira "
        "vexatoria, ofensiva, discriminatoria ou que atente contra a sua honra, dignidade ou reputacao;",
        "Nao ceder, vender ou transferir o direito de uso da imagem do(a) AUTORIZANTE a "
        "terceiros sem previa autorizacao por escrito do(a) mesmo(a);",
        "Utilizar a imagem exclusivamente para as finalidades descritas neste instrumento.",
    ]
    for i, item in enumerate(limites, 1):
        r.numbered_item(i, item)

    # === SEÇÃO VII — REVOGAÇÃO ===
    r.section_title("VII - REVOGACAO")
    r.paragraph(
        "O(a) AUTORIZANTE podera revogar a presente autorizacao a qualquer momento, "
        "mediante notificacao escrita a CONTRATANTE, com antecedencia minima de 30 (trinta) "
        "dias. A revogacao nao retroage aos usos ja realizados em conformidade com este "
        "instrumento ate a data de recebimento da notificacao."
    )

    # === SEÇÃO VIII — DISPOSIÇÕES GERAIS ===
    r.section_title("VIII - DISPOSICOES GERAIS")
    r.spacer(2)
    gerais = [
        "Este termo e regido pelas leis da Republica Federativa do Brasil, em especial pelo "
        "Codigo Civil Brasileiro (Lei n\xba 10.406/2002), pela Lei Geral de Protecao de Dados "
        "Pessoais (Lei n\xba 13.709/2018 - LGPD) e pela Consolidacao das Leis do Trabalho (CLT).",
        "Fica eleito o Foro da Comarca de Teresina - PI para dirimir quaisquer controversias "
        "oriundas deste instrumento, com renuncia expressa a qualquer outro, por mais "
        "privilegiado que seja.",
        "As partes declaram ter lido e compreendido integralmente o presente instrumento, "
        "concordando com todos os seus termos e condicoes.",
    ]
    for i, item in enumerate(gerais, 1):
        r.numbered_item(i, item)

    # === ASSINATURAS ===
    r.spacer(16)
    r._check_page(160)

    r.hline(ML, TW, 0.6)
    r.move_down(6)

    # Local e data
    date_str = "Teresina - PI, _______ de _________________________ de _________."
    r.text_at(ML, r.y - FS_BODY, date_str, FONT_REG, FS_BODY)
    r.move_down(FS_BODY + 40)

    # Assinaturas principais
    r.sig_block(ML, "GOLDEN FEET THE LTDA",
                "CNPJ n\xba 53.882.729/0001-03", "CONTRATANTE")
    r.sig_block(ML + pt(90), "AUTORIZANTE (Funcionario)",
                "Nome: _______________________________",
                "CPF: ________________________________")

    r.move_down(55)

    # Testemunhas
    r.paragraph("Testemunhas:", FONT_BOLD, FS_SMALL)
    r.move_down(35)
    r.sig_block(ML, "Testemunha 1",
                "Nome: _______________________________",
                "CPF: ________________________________")
    r.sig_block(ML + pt(90), "Testemunha 2",
                "Nome: _______________________________",
                "CPF: ________________________________")

    pages_content = r.finish()

    # -----------------------------------------------------------------------
    # Montar PDF
    # -----------------------------------------------------------------------
    for content in pages_content:
        new_page(content)

    # Pages dict
    kids = " ".join(f"{n} 0 R" for n in page_nums)
    pages_num = w.add_object(
        f"<< /Type /Pages /Count {len(page_nums)} /Kids [{kids}] >>"
    )
    # Atualizar parent em cada página
    for pn in page_nums:
        obj = w.objects[pn - 1].decode("latin-1")
        obj = obj.replace(">>", f"/Parent {pages_num} 0 R >>", 1)
        w.objects[pn - 1] = obj.encode("latin-1")

    catalog_num = w.add_object(
        f"<< /Type /Catalog /Pages {pages_num} 0 R >>"
    )

    return w.build(catalog_num)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    output_path = os.path.join(os.path.dirname(__file__), "Termo_Uso_Imagem_GoldenFeet.pdf")
    pdf_bytes = make_document()
    with open(output_path, "wb") as f:
        f.write(pdf_bytes)
    print(f"PDF gerado com sucesso: {output_path}")
    print(f"Tamanho: {len(pdf_bytes):,} bytes")
