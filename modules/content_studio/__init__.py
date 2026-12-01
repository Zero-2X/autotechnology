"""Content studio domain helpers."""

from .service import ContentStudioError, build_content_studio, locale_for_platform, supported_platforms
from .contributions import AUTHORING_MODES, CONTRIBUTION_KINDS, StudioContributionError, StudioContributionService
from .experiments import ExperimentWorkspaceError, ExperimentWorkspaceService
from .series import EditorialSeriesError, EditorialSeriesService
from .source_import import SourceImportError, fetch_source_snapshot
from .video import VideoAssemblyError, assemble_image_video
from .video_qa import inspect_video_file, resolve_ffprobe
from .shot_library import SHOT_LIBRARY_VERSION, shot_catalog

__all__ = [
    "ContentStudioError",
    "AUTHORING_MODES",
    "CONTRIBUTION_KINDS",
    "StudioContributionError",
    "StudioContributionService",
    "ExperimentWorkspaceError",
    "ExperimentWorkspaceService",
    "EditorialSeriesError",
    "EditorialSeriesService",
    "SourceImportError",
    "VideoAssemblyError",
    "assemble_image_video",
    "inspect_video_file",
    "resolve_ffprobe",
    "SHOT_LIBRARY_VERSION",
    "shot_catalog",
    "build_content_studio",
    "fetch_source_snapshot",
    "locale_for_platform",
    "supported_platforms",
]
