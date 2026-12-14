"""Semantic tagging for the research reports rendered with ReportLab."""

from contextlib import contextmanager

from reportlab.pdfbase.pdfdoc import PDFArray, PDFDictionary, PDFName, PDFString, PDFtrue
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph


class TaggedCanvas(Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.structure = PDFDictionary()
        self.document = PDFDictionary()
        self.parents = []
        self.elements = [(self.document, [])]
        self.page_elements = []

    @contextmanager
    def element(self, role, *, marked=False, alt=None):
        parent, children = self.elements[-1]
        node = PDFDictionary(dict(Type=PDFName("StructElem"), S=PDFName(role),
                                  P=self._doc.Reference(parent)))
        reference = self._doc.Reference(node)
        children.append(reference)
        logical_children = []
        self.elements.append((node, logical_children))
        if alt is not None:
            node["Alt"] = PDFString(alt)
        if role == "TH":
            node["A"] = PDFDictionary(dict(O=PDFName("Table"), Scope=PDFName("Column")))
        if marked:
            mcid = len(self.page_elements)
            node["Pg"] = self._doc.thisPageRef()
            self.page_elements.append(reference)
            logical_children.append(mcid)
            self.addLiteral(f"/{role} <</MCID {mcid}>> BDC")
        try:
            yield
        finally:
            if marked:
                self.addLiteral("EMC")
            self.elements.pop()
            node["K"] = PDFArray(logical_children)

    @contextmanager
    def artifact(self):
        self.addLiteral("/Artifact BMC")
        try:
            yield
        finally:
            self.addLiteral("EMC")

    def showPage(self):
        super().showPage()
        page = self._doc.Pages.pages[-1]
        page.__NoDefault__ = [*page.__NoDefault__, "StructParents", "Tabs"]
        page.StructParents = len(self.parents) // 2
        page.Tabs = PDFName("S")
        self.parents.extend((page.StructParents, PDFArray(self.page_elements)))
        self.page_elements = []

    def save(self):
        if self._code:
            self.showPage()
        self.document["Type"] = PDFName("StructElem")
        self.document["S"] = PDFName("Document")
        self.document["P"] = self._doc.Reference(self.structure)
        self.document["K"] = PDFArray(self.elements[0][1])
        self.structure["Type"] = PDFName("StructTreeRoot")
        self.structure["K"] = self._doc.Reference(self.document)
        self.structure["ParentTree"] = self._doc.Reference(PDFDictionary(dict(Nums=PDFArray(self.parents))))
        self.structure["ParentTreeNextKey"] = len(self.parents) // 2
        catalog = self._doc.Catalog
        catalog.StructTreeRoot = self.structure
        catalog.MarkInfo = PDFDictionary(dict(Marked=PDFtrue))
        catalog.Lang = PDFString("en")
        catalog.ViewerPreferences = PDFDictionary(dict(DisplayDocTitle=PDFtrue))
        super().save()


class TaggedParagraph(Paragraph):
    def draw(self):
        headings = {
            "Title": "H1", "Heading2": "H2",
            "InvestorTitle": "H1", "InvestorHeading": "H2",
        }
        with self.canv.element(headings.get(self.style.name, "P"), marked=True):
            super().draw()


def tag_table(table):
    """ReportLab propagates the callback to each table fragment after a split."""
    stack = []

    def render(fragment, event, *args):
        canvas = fragment.canv
        if event == "startTable":
            manager = canvas.element("Table")
        elif event == "startRow":
            manager = canvas.element("TR")
        elif event == "startCell":
            manager = canvas.element("TH" if args[0] < fragment.repeatRows else "TD", marked=True)
        elif event in {"startBG", "startLines"}:
            manager = canvas.artifact()
        else:
            stack.pop().__exit__(None, None, None)
            return
        manager.__enter__()
        stack.append(manager)

    table._renderCB = render
    return table
