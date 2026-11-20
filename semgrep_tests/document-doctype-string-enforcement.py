from frappe.model.document import Document


# ruleid: document-doctype-string-enforcement
class MissingDoctype(Document):
    pass


# ruleid: document-doctype-string-enforcement
class NotAString(Document):
    _doctype = 123


# ruleid: document-doctype-string-enforcement
class AnnotatedNotAString(Document):
    _doctype: int = 5


# ruleid: document-doctype-string-enforcement
class WithMixin(Mixin, Document):
    title: str


# ok: document-doctype-string-enforcement
class Plain(Document):
    _doctype = "Plain"


# ok: document-doctype-string-enforcement
class Annotated(Document):
    _doctype: str = "Annotated"

    def validate(self) -> None:
        pass


# ok: document-doctype-string-enforcement
class Valid(Document):
    _doctype = "Valid"


# ok: document-doctype-string-enforcement
class NotADocument:
    pass
