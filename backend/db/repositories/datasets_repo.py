import json
import uuid


def _dict(row):
    return dict(row) if row is not None else None


def create_dataset(db, identifier, name, description=""):
    with db.connect() as connection:
        cursor = connection.execute(
            "INSERT INTO datasets (identifier, name, description, status) "
            "VALUES (?, ?, ?, 'draft')",
            (identifier.lower(), name.strip(), description.strip()),
        )
        return cursor.lastrowid


def list_datasets(db):
    with db.connect() as connection:
        rows = connection.execute(
            "SELECT d.*, "
            "(SELECT COUNT(*) FROM dataset_samples s WHERE s.dataset_id=d.id) "
            "AS sample_count, "
            "(SELECT COUNT(*) FROM dataset_categories c "
            "WHERE c.dataset_id=d.id) AS category_count "
            "FROM datasets d ORDER BY d.updated_at DESC, d.id DESC"
        ).fetchall()
        return [dict(row) for row in rows]


def get_dataset(db, dataset_id):
    with db.connect() as connection:
        row = connection.execute(
            "SELECT d.*, "
            "(SELECT COUNT(*) FROM dataset_samples s WHERE s.dataset_id=d.id) "
            "AS sample_count, "
            "(SELECT COUNT(*) FROM dataset_categories c "
            "WHERE c.dataset_id=d.id) AS category_count "
            "FROM datasets d WHERE d.id=?",
            (dataset_id,),
        ).fetchone()
        return _dict(row)


def update_dataset(db, dataset_id, name=None, description=None, status=None):
    fields = []
    values = []
    if name is not None:
        fields.append("name=?")
        values.append(name.strip())
    if description is not None:
        fields.append("description=?")
        values.append(description.strip())
    if status is not None:
        fields.append("status=?")
        values.append(status)
    if not fields:
        return
    fields.append("updated_at=CURRENT_TIMESTAMP")
    values.append(dataset_id)
    with db.connect() as connection:
        connection.execute(
            f"UPDATE datasets SET {', '.join(fields)} WHERE id=?",
            values,
        )


def create_category(db, dataset_id, identifier, label, description=""):
    with db.connect() as connection:
        cursor = connection.execute(
            "INSERT INTO dataset_categories "
            "(dataset_id, identifier, label, description, status) "
            "VALUES (?, ?, ?, ?, 'active')",
            (
                dataset_id,
                identifier.lower(),
                label,
                description.strip(),
            ),
        )
        return cursor.lastrowid


def list_categories(db, dataset_id):
    with db.connect() as connection:
        rows = connection.execute(
            "SELECT c.*, "
            "(SELECT COUNT(*) FROM dataset_samples s WHERE s.category_id=c.id) "
            "AS sample_count "
            "FROM dataset_categories c "
            "WHERE c.dataset_id=? ORDER BY c.identifier",
            (dataset_id,),
        ).fetchall()
        return [dict(row) for row in rows]


def get_category(db, category_id):
    with db.connect() as connection:
        return _dict(
            connection.execute(
                "SELECT * FROM dataset_categories WHERE id=?",
                (category_id,),
            ).fetchone()
        )


def update_category(db, category_id, label=None, description=None, status=None):
    fields = []
    values = []
    if label is not None:
        fields.append("label=?")
        values.append(label)
    if description is not None:
        fields.append("description=?")
        values.append(description.strip())
    if status is not None:
        fields.append("status=?")
        values.append(status)
    if not fields:
        return
    values.append(category_id)
    with db.connect() as connection:
        connection.execute(
            f"UPDATE dataset_categories SET {', '.join(fields)} WHERE id=?",
            values,
        )


def delete_category(db, category_id):
    with db.connect() as connection:
        sample_count = connection.execute(
            "SELECT COUNT(*) FROM dataset_samples WHERE category_id=?",
            (category_id,),
        ).fetchone()[0]
        if sample_count:
            return False
        session_count = connection.execute(
            "SELECT COUNT(*) FROM dataset_collection_sessions WHERE category_id=?",
            (category_id,),
        ).fetchone()[0]
        if session_count:
            return False
        connection.execute(
            "DELETE FROM dataset_categories WHERE id=?",
            (category_id,),
        )
        return True


def start_collection_session(db, dataset_id, category_id):
    session_uuid = uuid.uuid4().hex
    with db.connect() as connection:
        cursor = connection.execute(
            "INSERT INTO dataset_collection_sessions "
            "(session_uuid, dataset_id, category_id, status) "
            "VALUES (?, ?, ?, 'active')",
            (session_uuid, dataset_id, category_id),
        )
        return cursor.lastrowid, session_uuid


def get_active_collection_session(db, session_uuid, dataset_id):
    with db.connect() as connection:
        return _dict(
            connection.execute(
                "SELECT * FROM dataset_collection_sessions "
                "WHERE session_uuid=? AND dataset_id=? AND status='active'",
                (session_uuid, dataset_id),
            ).fetchone()
        )


def stop_collection_session(db, session_uuid, dataset_id):
    with db.connect() as connection:
        connection.execute(
            "UPDATE dataset_collection_sessions "
            "SET status='stopped', stopped_at=CURRENT_TIMESTAMP "
            "WHERE session_uuid=? AND dataset_id=?",
            (session_uuid, dataset_id),
        )


def increment_collection_count(db, collection_session_id):
    with db.connect() as connection:
        connection.execute(
            "UPDATE dataset_collection_sessions "
            "SET sample_count=sample_count+1 "
            "WHERE id=?",
            (collection_session_id,),
        )


def add_dataset_sample(
    db,
    dataset_id,
    category_id,
    collection_session_id,
    session_uuid,
    handedness,
    features,
    is_duplicate,
):
    with db.connect() as connection:
        sample_uuid = uuid.uuid4().hex
        cursor = connection.execute(
            "INSERT INTO dataset_samples "
            "(sample_uuid, dataset_id, category_id, collection_session_id, "
            "handedness, features_json, original_category_id, "
            "status, is_duplicate) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)",
            (
                sample_uuid,
                dataset_id,
                category_id,
                collection_session_id,
                handedness,
                json.dumps(features, separators=(",", ":")),
                category_id,
                int(is_duplicate),
            ),
        )
        return cursor.lastrowid, sample_uuid


def list_dataset_samples(db, dataset_id, status=None, limit=200):
    limit = min(max(int(limit), 1), 500)
    query = (
        "SELECT s.*, c.identifier AS category_identifier, c.label AS category_label, "
        "cs.session_uuid AS collection_session_uuid "
        "FROM dataset_samples s "
        "LEFT JOIN dataset_categories c ON c.id=s.category_id "
        "LEFT JOIN dataset_collection_sessions cs "
        "ON cs.id=s.collection_session_id "
        "WHERE s.dataset_id=?"
    )
    values = [dataset_id]
    if status:
        query += " AND s.status=?"
        values.append(status)
    query += " ORDER BY s.collected_at DESC, s.id DESC LIMIT ?"
    values.append(limit)
    with db.connect() as connection:
        rows = connection.execute(query, values).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            try:
                item["features"] = json.loads(item["features_json"])
            except json.JSONDecodeError:
                item["features"] = []
            result.append(item)
        return result


def get_dataset_sample(db, sample_id):
    with db.connect() as connection:
        row = connection.execute(
            "SELECT s.*, c.identifier AS category_identifier, c.label AS category_label, "
            "cs.session_uuid AS collection_session_uuid "
            "FROM dataset_samples s "
            "LEFT JOIN dataset_categories c ON c.id=s.category_id "
            "LEFT JOIN dataset_collection_sessions cs "
            "ON cs.id=s.collection_session_id "
            "WHERE s.id=?",
            (sample_id,),
        ).fetchone()
        item = _dict(row)
        if item:
            try:
                item["features"] = json.loads(item["features_json"])
            except json.JSONDecodeError:
                item["features"] = []
        return item


def update_sample_review(
    db,
    sample_id,
    status,
    category_id,
    note,
    action,
):
    with db.connect() as connection:
        sample = connection.execute(
            "SELECT category_id FROM dataset_samples WHERE id=?",
            (sample_id,),
        ).fetchone()
        if not sample:
            return False
        from_category_id = sample["category_id"]
        connection.execute(
            "UPDATE dataset_samples "
            "SET category_id=?, status=?, review_note=?, reviewed_at=CURRENT_TIMESTAMP "
            "WHERE id=?",
            (category_id, status, note.strip(), sample_id),
        )
        connection.execute(
            "INSERT INTO dataset_review_history "
            "(sample_id, action, from_category_id, to_category_id, note) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                sample_id,
                action,
                from_category_id,
                category_id,
                note.strip(),
            ),
        )
        return True


def list_review_history(db, sample_id):
    with db.connect() as connection:
        rows = connection.execute(
            "SELECT * FROM dataset_review_history "
            "WHERE sample_id=? ORDER BY reviewed_at DESC, id DESC",
            (sample_id,),
        ).fetchall()
        return [dict(row) for row in rows]


def count_approved(db, dataset_id):
    with db.connect() as connection:
        row = connection.execute(
            "SELECT COUNT(*) FROM dataset_samples "
            "WHERE dataset_id=? AND status='approved'",
            (dataset_id,),
        ).fetchone()
        return row[0]


def next_export_version(db, dataset_id):
    with db.connect() as connection:
        row = connection.execute(
            "SELECT COALESCE(MAX(version), 0) FROM dataset_exports WHERE dataset_id=?",
            (dataset_id,),
        ).fetchone()
        return row[0] + 1


def add_export(db, **values):
    with db.connect() as connection:
        cursor = connection.execute(
            "INSERT INTO dataset_exports "
            "(dataset_id, version, sample_count, category_count, "
            "train_ratio, validation_ratio, test_ratio, random_seed, "
            "output_dir, metadata_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                values["dataset_id"],
                values["version"],
                values["sample_count"],
                values["category_count"],
                values["train_ratio"],
                values["validation_ratio"],
                values["test_ratio"],
                values["random_seed"],
                values["output_dir"],
                json.dumps(values["metadata"], ensure_ascii=False),
            ),
        )
        return cursor.lastrowid


def list_exports(db, dataset_id):
    with db.connect() as connection:
        rows = connection.execute(
            "SELECT * FROM dataset_exports WHERE dataset_id=? ORDER BY version DESC",
            (dataset_id,),
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            try:
                item["metadata"] = json.loads(item["metadata_json"])
            except json.JSONDecodeError:
                item["metadata"] = {}
            result.append(item)
        return result
