"""Local workspace composition root; no platform publishing or module registry."""
from modules.content_studio.source_library import ContentSourceLibrary
from modules.content_studio.source_ports import SourceLibraryServices
from modules.provenance.source import SourceService
from modules.provenance.rights import RightsService
from modules.provenance.guard import RightsGuardService
from modules.knowledge import KnowledgeService
from modules.knowledge.infrastructure.knowledge_schema import initialize
from modules.topic.grounding import TopicGroundingService


def _rights(connection, lock):
    service = RightsService(connection=connection)
    service._lock = lock
    return service


def _guard(rights, lock):
    service = RightsGuardService(rights_service=rights)
    service._lock = lock
    return service


SOURCE_LIBRARY_SERVICES = SourceLibraryServices(SourceService, _rights, _guard, initialize)


def create_source_library(path, **options):
    return ContentSourceLibrary(path, services=SOURCE_LIBRARY_SERVICES, **options)


def create_topic_grounding(briefs, library, knowledge=None):
    knowledge = knowledge if knowledge is not None else KnowledgeService(connection=library.connection, transaction_lock=library.lock)
    # Preserve the original shared connection/lock transaction composition.
    knowledge._lock = library.lock
    return TopicGroundingService(briefs, library, knowledge)
