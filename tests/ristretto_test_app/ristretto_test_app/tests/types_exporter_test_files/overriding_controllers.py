# Classes another app puts in place of the test DocTypes' controllers with override_doctype_class.
from ristretto_test_app.test_module.doctype.types_exporter_test_child.types_exporter_test_child import (
	TypesExporterTestChild,
)
from ristretto_test_app.test_module.doctype.types_exporter_test_options.types_exporter_test_options import (
	TypesExporterTestOptions,
)


class OverridingOptions(TypesExporterTestOptions):
	pass


class OverridingChild(TypesExporterTestChild):
	pass
