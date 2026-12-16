"""SQLite appointment persistence with mandatory record-owner scoping."""

import sqlite3

from app.domain_errors import NotFoundError
from app.infrastructure.database import Database
from app.infrastructure.time_utils import parse_device_datetime, serialize_device_datetime
from app.models.appointment import Appointment
from app.repositories.ports import AppointmentRepositoryPort


class SQLiteAppointmentRepository(AppointmentRepositoryPort):
    def __init__(self, database: Database):
        self._database = database

    @staticmethod
    def _to_appointment(row: sqlite3.Row | None) -> Appointment | None:
        if row is None:
            return None
        return Appointment(
            id=row["id"],
            owner_id=row["owner_id"],
            title=row["title"],
            start_time=parse_device_datetime(row["start_time"]),
            end_time=parse_device_datetime(row["end_time"]),
            location=row["location"],
            notes=row["notes"],
        )

    def add(self, appointment: Appointment) -> Appointment:
        with self._database.connection() as connection:
            connection.execute(
                """INSERT INTO appointments
                   (id, owner_id, title, start_time, end_time, location, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    appointment.id,
                    appointment.owner_id,
                    appointment.title,
                    serialize_device_datetime(appointment.start_time),
                    serialize_device_datetime(appointment.end_time),
                    appointment.location,
                    appointment.notes,
                ),
            )
        return appointment

    def find_by_id(self, owner_id: str, appointment_id: str) -> Appointment | None:
        with self._database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM appointments WHERE id = ? AND owner_id = ?",
                (appointment_id, owner_id),
            ).fetchone()
        return self._to_appointment(row)

    def list_for_owner(self, owner_id: str) -> list[Appointment]:
        with self._database.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM appointments WHERE owner_id = ?",
                (owner_id,),
            ).fetchall()
        return [self._to_appointment(row) for row in rows if row is not None]

    def update(self, appointment: Appointment) -> Appointment:
        with self._database.connection() as connection:
            cursor = connection.execute(
                """UPDATE appointments
                   SET title = ?, start_time = ?, end_time = ?, location = ?, notes = ?
                   WHERE id = ? AND owner_id = ?""",
                (
                    appointment.title,
                    serialize_device_datetime(appointment.start_time),
                    serialize_device_datetime(appointment.end_time),
                    appointment.location,
                    appointment.notes,
                    appointment.id,
                    appointment.owner_id,
                ),
            )
            if cursor.rowcount != 1:
                raise NotFoundError("Appointment was not found.")
        return appointment

    def delete(self, owner_id: str, appointment_id: str) -> None:
        with self._database.connection() as connection:
            cursor = connection.execute(
                "DELETE FROM appointments WHERE id = ? AND owner_id = ?",
                (appointment_id, owner_id),
            )
            if cursor.rowcount != 1:
                raise NotFoundError("Appointment was not found.")
