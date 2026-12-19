import csv
import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from datetime import UTC, datetime

from backend.db.repositories import datasets_repo
from backend.infra.paths import app_data_dir
from core.constants import FEATURE_LEN
from core.labels import VOCABULARY


def _error(code, message):
    return {"ok": False, "error": {"code": code, "message": message}}


def validate_identifier(value):
    if not isinstance(value, str):
        return False
    value = value.strip()
    return 1 <= len(value) <= 64 and all(
        char.isalnum() or char in {"_", "-"} for char in value
    )


def validate_name(value, maximum=120):
    return isinstance(value, str) and 1 <= len(value.strip()) <= maximum


class DatasetService:
    def __init__(self, db, sessions):
        self.db = db
        self.sessions = sessions

    def _require_admin(self):
        session = self.sessions.get()
        if not session or session.get("is_guest") or session.get("role") != "admin":
            raise PermissionError("Dataset management requires an admin session.")
        return session

    def _admin_result(self, operation):
        try:
            return {"ok": True, "data": operation()}
        except PermissionError as exc:
            return _error("FORBIDDEN", str(exc))
        except ValueError as exc:
            return _error("VALIDATION", str(exc))
        except TypeError as exc:
            return _error("VALIDATION", str(exc))
        except (OSError, RuntimeError) as exc:
            return _error("DATASET_ERROR", str(exc))

    def list_datasets(self):
        try:
            self._require_admin()
            return {
                "ok": True,
                "data": {"datasets": datasets_repo.list_datasets(self.db)},
            }
        except PermissionError as exc:
            return _error("FORBIDDEN", str(exc))

    def create_dataset(self, identifier, name, description=""):
        return self._admin_result(
            lambda: self._create_dataset(identifier, name, description)
        )

    def _create_dataset(self, identifier, name, description):
        self._require_admin()
        if not validate_identifier(identifier):
            raise ValueError(
                "Dataset identifier must contain 1 to 64 letters, digits, underscores, or dashes."
            )
        if not validate_name(name):
            raise ValueError("Dataset name must contain 1 to 120 characters.")
        if not isinstance(description, str) or len(description) > 1000:
            raise ValueError("Description must be text up to 1000 characters.")
        dataset_id = datasets_repo.create_dataset(
            self.db,
            identifier,
            name,
            description,
        )
        return datasets_repo.get_dataset(self.db, dataset_id)

    def update_dataset(self, dataset_id, name=None, description=None, status=None):
        return self._admin_result(
            lambda: self._update_dataset(dataset_id, name, description, status)
        )

    def _update_dataset(self, dataset_id, name, description, status):
        self._require_admin()
        if not isinstance(dataset_id, int) or isinstance(dataset_id, bool):
            raise TypeError("Invalid dataset identifier.")
        if name is not None and not validate_name(name):
            raise ValueError("Dataset name must contain 1 to 120 characters.")
        if description is not None and (
            not isinstance(description, str) or len(description) > 1000
        ):
            raise ValueError("Description must be text up to 1000 characters.")
        if status is not None and status not in {"draft", "active", "archived"}:
            raise ValueError("Invalid dataset status.")
        datasets_repo.update_dataset(
            self.db,
            dataset_id,
            name=name,
            description=description,
            status=status,
        )
        return datasets_repo.get_dataset(self.db, dataset_id)

    def get_dataset(self, dataset_id):
        return self._admin_result(lambda: self._get_dataset(dataset_id))

    def _get_dataset(self, dataset_id):
        self._require_admin()
        if not isinstance(dataset_id, int) or isinstance(dataset_id, bool):
            raise TypeError("Invalid dataset identifier.")
        dataset = datasets_repo.get_dataset(self.db, dataset_id)
        if not dataset:
            raise ValueError("Dataset not found.")
        dataset["categories"] = datasets_repo.list_categories(self.db, dataset_id)
        dataset["quality"] = self._quality_report(dataset_id)
        dataset["exports"] = datasets_repo.list_exports(self.db, dataset_id)
        return dataset

    def list_categories(self, dataset_id):
        return self._admin_result(
            lambda: {"categories": datasets_repo.list_categories(self.db, dataset_id)}
        )

    def create_category(self, dataset_id, identifier, label, description=""):
        return self._admin_result(
            lambda: self._create_category(
                dataset_id,
                identifier,
                label,
                description,
            )
        )

    def _create_category(self, dataset_id, identifier, label, description):
        self._require_admin()
        if not isinstance(dataset_id, int) or isinstance(dataset_id, bool):
            raise TypeError("Invalid dataset identifier.")
        if not validate_identifier(identifier):
            raise ValueError(
                "Category identifier must contain 1 to 64 letters, digits, underscores, or dashes."
            )
        if not isinstance(label, str) or label not in VOCABULARY:
            raise ValueError(
                "Dataset category label must match an existing production vocabulary label."
            )
        if not isinstance(description, str) or len(description) > 1000:
            raise ValueError("Description must be text up to 1000 characters.")
        category_id = datasets_repo.create_category(
            self.db,
            dataset_id,
            identifier,
            label,
            description,
        )
        return datasets_repo.get_category(self.db, category_id)

    def update_category(self, category_id, label=None, description=None, status=None):
        return self._admin_result(
            lambda: self._update_category(
                category_id,
                label,
                description,
                status,
            )
        )

    def _update_category(self, category_id, label, description, status):
        self._require_admin()
        if not isinstance(category_id, int) or isinstance(category_id, bool):
            raise TypeError("Invalid category identifier.")
        if label is not None and label not in VOCABULARY:
            raise ValueError(
                "Dataset category label must match an existing production vocabulary label."
            )
        if status is not None and status not in {"active", "archived"}:
            raise ValueError("Invalid category status.")
        datasets_repo.update_category(
            self.db,
            category_id,
            label=label,
            description=description,
            status=status,
        )
        return datasets_repo.get_category(self.db, category_id)

    def delete_category(self, category_id):
        return self._admin_result(lambda: self._delete_category(category_id))

    def _delete_category(self, category_id):
        self._require_admin()
        if not isinstance(category_id, int) or isinstance(category_id, bool):
            raise TypeError("Invalid category identifier.")
        deleted = datasets_repo.delete_category(self.db, category_id)
        if not deleted:
            raise ValueError("Categories with samples cannot be deleted.")
        return {"deleted": True}

    def start_collection(self, dataset_id, category_id):
        return self._admin_result(
            lambda: self._start_collection(dataset_id, category_id)
        )

    def _start_collection(self, dataset_id, category_id):
        self._require_admin()
        if not isinstance(dataset_id, int) or isinstance(dataset_id, bool):
            raise TypeError("Invalid dataset identifier.")
        if not isinstance(category_id, int) or isinstance(category_id, bool):
            raise TypeError("Invalid category identifier.")
        dataset = datasets_repo.get_dataset(self.db, dataset_id)
        category = datasets_repo.get_category(self.db, category_id)
        if not dataset:
            raise ValueError("Dataset not found.")
        if not category or category["dataset_id"] != dataset_id:
            raise ValueError("Category not found in the selected dataset.")
        if category["status"] != "active":
            raise ValueError("Category is archived.")
        session_id, session_uuid = datasets_repo.start_collection_session(
            self.db,
            dataset_id,
            category_id,
        )
        return {
            "sessionId": session_id,
            "sessionUuid": session_uuid,
            "datasetId": dataset_id,
            "categoryId": category_id,
        }

    def stop_collection(self, dataset_id, session_uuid):
        return self._admin_result(
            lambda: self._stop_collection(dataset_id, session_uuid)
        )

    def _stop_collection(self, dataset_id, session_uuid):
        self._require_admin()
        if not isinstance(dataset_id, int) or isinstance(dataset_id, bool):
            raise TypeError("Invalid dataset identifier.")
        if not isinstance(session_uuid, str) or not session_uuid:
            raise ValueError("Invalid collection session.")
        session = datasets_repo.get_active_collection_session(
            self.db,
            session_uuid,
            dataset_id,
        )
        if not session:
            raise ValueError("Collection session not found or already stopped.")
        datasets_repo.stop_collection_session(
            self.db,
            session_uuid,
            dataset_id,
        )
        return {"stopped": True, "sessionUuid": session_uuid}

    @staticmethod
    def _valid_features(features, handedness):
        return (
            isinstance(features, list)
            and len(features) == FEATURE_LEN
            and handedness in {"Left", "Right"}
            and all(
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and math.isfinite(value)
                and -5 <= value <= 5
                for value in features
            )
        )

    def save_sample(
        self,
        dataset_id,
        session_uuid,
        category_id,
        handedness,
        features,
    ):
        return self._admin_result(
            lambda: self._save_sample(
                dataset_id,
                session_uuid,
                category_id,
                handedness,
                features,
            )
        )

    def _save_sample(
        self,
        dataset_id,
        session_uuid,
        category_id,
        handedness,
        features,
    ):
        self._require_admin()
        if not self._valid_features(features, handedness):
            raise ValueError(
                f"Landmarks must contain {FEATURE_LEN} finite floats "
                "from -5 to 5 with valid handedness."
            )
        session = datasets_repo.get_active_collection_session(
            self.db,
            session_uuid,
            dataset_id,
        )
        if not session:
            raise ValueError("Collection session is not active.")
        if session["category_id"] != category_id:
            raise ValueError("Category does not match the collection session.")
        existing = datasets_repo.list_dataset_samples(
            self.db,
            dataset_id,
            status=None,
            limit=500,
        )
        signature = tuple(round(float(value), 6) for value in features)
        is_duplicate = any(
            tuple(round(float(value), 6) for value in item["features"]) == signature
            for item in existing
        )
        sample_id, sample_uuid = datasets_repo.add_dataset_sample(
            self.db,
            dataset_id,
            category_id,
            session["id"],
            session_uuid,
            handedness,
            features,
            is_duplicate,
        )
        datasets_repo.increment_collection_count(self.db, session["id"])
        sample = datasets_repo.get_dataset_sample(self.db, sample_id)
        return {
            "sample": sample,
            "isDuplicate": bool(is_duplicate),
            "sampleUuid": sample_uuid,
        }

    def list_samples(self, dataset_id, status=None, limit=200):
        return self._admin_result(
            lambda: {
                "samples": datasets_repo.list_dataset_samples(
                    self.db,
                    dataset_id,
                    status=status,
                    limit=limit,
                )
            }
        )

    def review_sample(self, sample_id, action, category_id=None, note=""):
        return self._admin_result(
            lambda: self._review_sample(
                sample_id,
                action,
                category_id,
                note,
            )
        )

    def _review_sample(self, sample_id, action, category_id, note):
        self._require_admin()
        if not isinstance(sample_id, int) or isinstance(sample_id, bool):
            raise TypeError("Invalid sample identifier.")
        if action not in {"approved", "rejected", "reassigned"}:
            raise ValueError("Invalid review action.")
        sample = datasets_repo.get_dataset_sample(self.db, sample_id)
        if not sample:
            raise ValueError("Sample not found.")
        target_category_id = (
            category_id if category_id is not None else sample["category_id"]
        )
        if target_category_id is not None:
            category = datasets_repo.get_category(self.db, target_category_id)
            if not category or category["dataset_id"] != sample["dataset_id"]:
                raise ValueError("Category not found in the selected dataset.")
        if action in {"approved", "rejected"}:
            if target_category_id is None:
                raise ValueError("A category is required for this review.")
            status = "approved" if action == "approved" else "rejected"
            datasets_repo.update_sample_review(
                self.db,
                sample_id,
                status,
                target_category_id,
                note,
                action,
            )
        else:
            if category_id is None:
                raise ValueError("A new category is required for reassignment.")
            datasets_repo.update_sample_review(
                self.db,
                sample_id,
                "pending",
                category_id,
                note,
                "reassigned",
            )
        return datasets_repo.get_dataset_sample(self.db, sample_id)

    def get_quality(self, dataset_id):
        return self._admin_result(lambda: self._quality_report(dataset_id))

    def _quality_report(self, dataset_id):
        self._require_admin()
        if not isinstance(dataset_id, int) or isinstance(dataset_id, bool):
            raise TypeError("Invalid dataset identifier.")
        dataset = datasets_repo.get_dataset(self.db, dataset_id)
        if not dataset:
            raise ValueError("Dataset not found.")
        samples = datasets_repo.list_dataset_samples(
            self.db,
            dataset_id,
            status=None,
            limit=500,
        )
        categories = datasets_repo.list_categories(self.db, dataset_id)
        category_names = {
            category["id"]: category["identifier"] for category in categories
        }
        valid = 0
        invalid = 0
        duplicate = 0
        missing_category = 0
        pending = 0
        approved = 0
        rejected = 0
        per_category = Counter()
        signatures = set()
        for sample in samples:
            features = sample.get("features")
            valid_features = (
                isinstance(features, list)
                and len(features) == FEATURE_LEN
                and all(
                    isinstance(value, (int, float))
                    and not isinstance(value, bool)
                    and math.isfinite(value)
                    and -5 <= value <= 5
                    for value in features
                )
            )
            if valid_features:
                valid += 1
                signature = tuple(round(float(value), 6) for value in features)
                if signature in signatures:
                    duplicate += 1
                signatures.add(signature)
            else:
                invalid += 1
            if sample["category_id"] is None:
                missing_category += 1
            else:
                per_category[category_names.get(sample["category_id"], "unknown")] += 1
            if sample["status"] == "pending":
                pending += 1
            elif sample["status"] == "approved":
                approved += 1
            elif sample["status"] == "rejected":
                rejected += 1
        return {
            "datasetId": dataset_id,
            "featureSchemaVersion": "phase8-63-v1",
            "totalSamples": len(samples),
            "validSamples": valid,
            "invalidSamples": invalid,
            "duplicateWarnings": duplicate,
            "missingCategoryAssignments": missing_category,
            "pendingReview": pending,
            "approvedSamples": approved,
            "rejectedSamples": rejected,
            "perCategory": dict(sorted(per_category.items())),
        }

    def export_dataset(
        self,
        dataset_id,
        train_ratio=70,
        validation_ratio=15,
        test_ratio=15,
        seed=42,
    ):
        return self._admin_result(
            lambda: self._export_dataset(
                dataset_id,
                train_ratio,
                validation_ratio,
                test_ratio,
                seed,
            )
        )

    def _export_dataset(
        self,
        dataset_id,
        train_ratio,
        validation_ratio,
        test_ratio,
        seed,
    ):
        self._require_admin()
        if not all(
            isinstance(value, int) and not isinstance(value, bool)
            for value in (train_ratio, validation_ratio, test_ratio)
        ):
            raise ValueError("Split ratios must be integers.")
        if train_ratio < 0 or validation_ratio < 0 or test_ratio < 0:
            raise ValueError("Split ratios cannot be negative.")
        if train_ratio + validation_ratio + test_ratio != 100:
            raise ValueError("Train, validation, and test ratios must sum to 100.")
        if not isinstance(seed, int) or isinstance(seed, bool):
            raise TypeError("Random seed must be an integer.")
        dataset = datasets_repo.get_dataset(self.db, dataset_id)
        if not dataset:
            raise ValueError("Dataset not found.")
        approved = datasets_repo.list_dataset_samples(
            self.db,
            dataset_id,
            status="approved",
            limit=500,
        )
        if not approved:
            raise ValueError("No approved samples are available for export.")
        unknown_categories = sorted(
            {
                sample["category_label"]
                for sample in approved
                if sample["category_label"] not in VOCABULARY
            }
        )
        if unknown_categories:
            raise ValueError(
                "Approved samples use labels outside the production vocabulary: "
                + ", ".join(unknown_categories)
            )

        quality = self._quality_report(dataset_id)
        grouped = defaultdict(list)
        for sample in approved:
            group = (
                sample.get("collection_session_uuid")
                or f"sample-{sample['sample_uuid']}"
            )
            grouped[group].append(sample)
        groups = list(grouped.items())
        random.Random(seed).shuffle(groups)
        total = len(approved)
        test_count = round(total * test_ratio / 100)
        validation_count = round(total * validation_ratio / 100)
        test_samples = []
        validation_samples = []
        train_samples = []
        test_target = test_count
        validation_target = validation_count
        for _group_name, group_samples in groups:
            if len(test_samples) < test_target:
                test_samples.extend(group_samples)
            elif len(validation_samples) < validation_target:
                validation_samples.extend(group_samples)
            else:
                train_samples.extend(group_samples)

        version = datasets_repo.next_export_version(self.db, dataset_id)
        export_root = app_data_dir("dataset_exports")
        export_root.mkdir(parents=True, exist_ok=True)
        base_name = f"{dataset['identifier']}-v{version}"
        output_dir = export_root / base_name
        while output_dir.exists():
            version += 1
            base_name = f"{dataset['identifier']}-v{version}"
            output_dir = export_root / base_name
        output_dir.mkdir(parents=True)
        label_names = sorted(
            {
                sample["category_label"]
                for sample in approved
                if sample["category_label"] in VOCABULARY
            },
            key=lambda label: VOCABULARY.index(label),
        )

        def write_csv(filename, rows):
            header = [
                "label",
                "person_id",
                "handedness",
                "session_id",
                "timestamp",
                *[f"{axis}{index}" for index in range(21) for axis in ("x", "y", "z")],
            ]
            with (output_dir / filename).open(
                "w",
                newline="",
                encoding="utf-8",
            ) as handle:
                writer = csv.writer(handle)
                writer.writerow(header)
                for sample in rows:
                    writer.writerow(
                        [
                            sample["category_label"],
                            "",
                            sample["handedness"],
                            sample.get("collection_session_uuid")
                            or sample["sample_uuid"],
                            sample["collected_at"],
                            *sample["features"],
                        ]
                    )

        write_csv("train.csv", train_samples)
        write_csv("validation.csv", validation_samples)
        write_csv("test.csv", test_samples)
        (output_dir / "labels.json").write_text(
            json.dumps(label_names, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        metadata = {
            "datasetId": dataset["identifier"],
            "datasetName": dataset["name"],
            "datasetVersion": version,
            "featureSchemaVersion": "phase8-63-v1",
            "sampleCount": len(approved),
            "categoryCount": len(label_names),
            "trainRatio": train_ratio,
            "validationRatio": validation_ratio,
            "testRatio": test_ratio,
            "randomSeed": seed,
            "exportTimestamp": datetime.now(UTC).isoformat(),
            "quality": quality,
            "splitCounts": {
                "train": len(train_samples),
                "validation": len(validation_samples),
                "test": len(test_samples),
            },
            "groupSplit": "collection_session_uuid",
        }
        (output_dir / "quality_report.json").write_text(
            json.dumps(quality, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (output_dir / "README.md").write_text(
            "# MindMatrix SignBridge Dataset Export\n\n"
            "This export contains approved 63-feature landmark samples only.\n"
            "It uses the existing ML loader CSV format. The samples remain static-hand\n"
            "landmarks and no raw video or images are included.\n",
            encoding="utf-8",
        )
        manifest_names = (
            "train.csv",
            "validation.csv",
            "test.csv",
            "labels.json",
            "quality_report.json",
            "README.md",
        )
        manifest = {}
        overall = hashlib.sha256()
        for name in manifest_names:
            content = (output_dir / name).read_bytes()
            digest = hashlib.sha256(content).hexdigest()
            manifest[name] = digest
            overall.update(name.encode("utf-8"))
            overall.update(digest.encode("ascii"))
        metadata["checksum"] = overall.hexdigest()
        metadata["fileChecksums"] = manifest
        (output_dir / "dataset_metadata.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        export_id = datasets_repo.add_export(
            self.db,
            dataset_id=dataset_id,
            version=version,
            sample_count=len(approved),
            category_count=len(label_names),
            train_ratio=train_ratio,
            validation_ratio=validation_ratio,
            test_ratio=test_ratio,
            random_seed=seed,
            output_dir=str(output_dir),
            metadata=metadata,
        )
        return {
            "exportId": export_id,
            "version": version,
            "outputDir": str(output_dir),
            "metadata": metadata,
        }

    def list_exports(self, dataset_id):
        return self._admin_result(
            lambda: {"exports": datasets_repo.list_exports(self.db, dataset_id)}
        )
