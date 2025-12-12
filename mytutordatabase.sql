-- MySQL dump 10.13  Distrib 8.0.43, for Win64 (x86_64)
--
-- Host: localhost    Database: ye_repetitor
-- ------------------------------------------------------
-- Server version	8.0.43

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `applications`
--

DROP TABLE IF EXISTS `applications`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `applications` (
  `id` int NOT NULL AUTO_INCREMENT,
  `student_id` bigint NOT NULL,
  `tutor_id` bigint NOT NULL,
  `student_name` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `tutor_name` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `student_subjects` json DEFAULT NULL,
  `student_telegram` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `tutor_telegram` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `status` enum('pending','accepted','rejected','ended') COLLATE utf8mb4_unicode_ci DEFAULT 'pending',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_student_id` (`student_id`),
  KEY `idx_tutor_id` (`tutor_id`),
  KEY `idx_status` (`status`)
) ENGINE=InnoDB AUTO_INCREMENT=51 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `applications`
--

LOCK TABLES `applications` WRITE;
/*!40000 ALTER TABLE `applications` DISABLE KEYS */;
INSERT INTO `applications` VALUES (28,799989851,6972441419,'макс','Струмінський Захарій Володимирович','[\"Математика\", \"Українська мова\", \"Вища математика\", \"Програмування\", \"Дошкільна освіта\"]','@daylightee','@xllkebab','accepted','2025-10-30 12:12:45','2025-10-30 12:13:18'),(32,1108634314,6972441419,'fewgweg','Струмінський Захарій Володимирович','[\"Математика\", \"Англійська мова\", \"Українська мова\", \"Програмування\"]','@ZakhariySt','@xllkebab','rejected','2025-11-01 12:59:10','2025-11-26 15:53:51'),(36,1108634314,6972441419,'fewgweg','Струмінський Захарій Володимирович','[\"Математика\"]','@ZakhariySt','@xllkebab','accepted','2025-11-27 12:35:08','2025-11-27 12:35:48'),(37,6972441419,1108634314,'Опледко Василь Олександрович','Струмінський Захарій Володимирович','[\"Математика\"]','@xllkebab','@ZakhariySt','rejected','2025-11-27 13:22:58','2025-11-29 09:43:22'),(38,986630875,1108634314,'Захара','Струмінський Захарій Володимирович','[\"Математика\"]','@Calam1tas','@ZakhariySt','rejected','2025-11-27 19:08:31','2025-11-27 19:45:17'),(39,986630875,831431980,'Захара','Алвтвьул ьалаліій','[\"Математика\"]','@Calam1tas','@valikkqwe','pending','2025-11-27 19:45:59','2025-11-27 19:45:59'),(40,6972441419,986630875,'Опледко Василь Олександрович','ПІБ','[\"Історія\"]','@xllkebab','@Calam1tas','rejected','2025-11-27 19:55:39','2025-11-29 09:43:27'),(41,979876198,1108634314,'Неля','Струмінський Захарій Володимирович','[\"Математика\"]','@немає','@ZakhariySt','accepted','2025-11-28 19:09:02','2025-11-28 19:09:54'),(42,6972441419,1108634314,'Захарій Володимирович','Струмінський Захарій Володимирович','[\"Математика\"]','@xllkebab','@ZakhariySt','rejected','2025-11-29 09:43:37','2025-11-29 21:02:39'),(43,216332211,1108634314,'Юра','Струмінський Захарій Володимирович','[\"Математика\"]','@StrumYura','@ZakhariySt','accepted','2025-11-29 18:53:00','2025-11-29 18:53:12'),(44,6972441419,1108634314,'Захарій Володимирович','Струмінський Захарій Володимирович','[\"Математика\"]','@xllkebab','@ZakhariySt','rejected','2025-11-29 21:02:51','2025-12-04 08:30:38'),(45,825861740,1108634314,'Камілла','Струмінський Захарій Володимирович','[\"Математика\"]','@miiillys','@ZakhariySt','rejected','2025-11-29 21:05:21','2025-11-29 21:06:35'),(46,825861740,1108634314,'Камілла','Струмінський Захарій Володимирович','[\"Математика\"]','@miiillys','@ZakhariySt','accepted','2025-11-29 21:06:59','2025-11-29 21:07:14'),(47,6972441419,1108634314,'Опель Хонда Мерседесович','Струмінський Захарій Володимирович','[\"Математика\"]','@xllkebab','@ZakhariySt','ended','2025-12-04 08:30:55','2025-12-04 08:33:48'),(48,6972441419,1108634314,'Млуоптклаоаи','Струмінський Захарій Володимирович','[\"Математика\"]','@xllkebab','@ZakhariySt','accepted','2025-12-04 08:37:06','2025-12-04 08:37:19'),(49,1130220849,1108634314,'Лілія','Струмінський Захарій Володимирович','[\"Математика\"]','@lily_ustr','@ZakhariySt','accepted','2025-12-04 10:26:22','2025-12-04 10:26:38'),(50,1670768866,831431980,'Олена','Алвтвьул ьалаліій','[\"Українська мова\"]','@OlKochan','@valikkqwe','pending','2025-12-04 10:27:06','2025-12-04 10:27:06');
/*!40000 ALTER TABLE `applications` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `commission_history`
--

DROP TABLE IF EXISTS `commission_history`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `commission_history` (
  `id` int NOT NULL AUTO_INCREMENT,
  `tutor_id` bigint NOT NULL,
  `lesson_id` int DEFAULT NULL,
  `amount` decimal(10,2) NOT NULL,
  `rate` decimal(5,2) NOT NULL,
  `lesson_price` decimal(10,2) DEFAULT NULL,
  `lesson_duration` int DEFAULT NULL,
  `type` enum('charge','payment') COLLATE utf8mb4_unicode_ci DEFAULT 'charge',
  `description` text COLLATE utf8mb4_unicode_ci,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_tutor_id` (`tutor_id`),
  KEY `idx_type` (`type`)
) ENGINE=InnoDB AUTO_INCREMENT=10 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `commission_history`
--

LOCK TABLES `commission_history` WRITE;
/*!40000 ALTER TABLE `commission_history` DISABLE KEYS */;
INSERT INTO `commission_history` VALUES (1,1108634314,18,123.75,15.00,275.00,180,'charge','Комісія за урок #18','2025-11-27 18:02:31'),(2,1108634314,19,41.25,15.00,275.00,60,'charge','Комісія за урок #19','2025-11-27 18:06:56'),(3,1108634314,21,41.25,15.00,275.00,60,'charge','Комісія за урок #21','2025-11-27 19:16:52'),(4,986630875,22,105.00,15.00,700.00,60,'charge','Комісія за урок #22','2025-11-27 19:58:37'),(5,1108634314,NULL,100.00,0.00,NULL,NULL,'payment','Оплата (адмін ID:1108634314)','2025-11-28 10:17:28'),(6,1108634314,23,41.25,15.00,275.00,60,'charge','Комісія за урок #23','2025-11-28 19:13:45'),(7,1108634314,25,99.00,12.00,275.00,180,'charge','Комісія за урок #25','2025-11-29 18:55:51'),(8,1108634314,NULL,150.00,0.00,NULL,NULL,'payment','Оплата (адмін ID:1108634314)','2025-11-29 20:22:38'),(9,1108634314,26,16.50,12.00,275.00,30,'charge','Комісія за урок #26','2025-11-29 20:48:06');
/*!40000 ALTER TABLE `commission_history` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `lesson_confirmations`
--

DROP TABLE IF EXISTS `lesson_confirmations`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `lesson_confirmations` (
  `id` int NOT NULL AUTO_INCREMENT,
  `lesson_id` int NOT NULL,
  `student_id` bigint NOT NULL,
  `tutor_id` bigint NOT NULL,
  `student_confirmed` tinyint(1) DEFAULT '0',
  `tutor_confirmed` tinyint(1) DEFAULT '0',
  `student_confirmed_at` timestamp NULL DEFAULT NULL,
  `tutor_confirmed_at` timestamp NULL DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `unique_lesson` (`lesson_id`),
  KEY `idx_lesson` (`lesson_id`),
  KEY `idx_users` (`student_id`,`tutor_id`)
) ENGINE=InnoDB AUTO_INCREMENT=24 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `lesson_confirmations`
--

LOCK TABLES `lesson_confirmations` WRITE;
/*!40000 ALTER TABLE `lesson_confirmations` DISABLE KEYS */;
INSERT INTO `lesson_confirmations` VALUES (1,7,1108634314,6972441419,1,1,'2025-11-26 15:50:00','2025-11-26 15:49:56','2025-11-26 15:49:56'),(2,8,1108634314,6972441419,1,1,'2025-11-26 15:51:38','2025-11-26 15:51:35','2025-11-26 15:51:35'),(3,9,1108634314,6972441419,0,1,NULL,'2025-11-27 12:36:55','2025-11-27 12:36:55'),(4,10,6972441419,1108634314,1,1,'2025-11-27 17:07:32','2025-11-27 17:07:15','2025-11-27 17:07:15'),(5,11,6972441419,1108634314,1,1,'2025-11-27 17:07:35','2025-11-27 17:07:29','2025-11-27 17:07:29'),(6,12,6972441419,1108634314,1,1,'2025-11-27 17:18:10','2025-11-27 17:20:08','2025-11-27 17:17:23'),(7,13,6972441419,1108634314,1,1,'2025-11-27 17:33:26','2025-11-27 17:33:20','2025-11-27 17:33:20'),(8,15,6972441419,1108634314,1,1,'2025-11-27 17:38:37','2025-11-27 17:38:34','2025-11-27 17:38:34'),(9,16,6972441419,1108634314,1,1,'2025-11-27 17:45:18','2025-11-27 17:45:14','2025-11-27 17:45:14'),(10,17,6972441419,1108634314,1,1,'2025-11-27 17:52:51','2025-11-27 17:52:49','2025-11-27 17:52:49'),(11,18,6972441419,1108634314,1,1,'2025-11-27 18:02:31','2025-11-27 18:02:29','2025-11-27 18:02:29'),(12,19,6972441419,1108634314,1,1,'2025-11-27 18:06:56','2025-11-27 18:06:47','2025-11-27 18:06:47'),(13,20,986630875,1108634314,0,1,NULL,'2025-11-27 19:15:04','2025-11-27 19:15:04'),(14,21,986630875,1108634314,1,1,'2025-11-27 19:16:52','2025-11-27 19:16:46','2025-11-27 19:16:46'),(15,22,6972441419,986630875,1,1,'2025-11-27 19:58:36','2025-11-27 19:58:29','2025-11-27 19:58:29'),(16,23,979876198,1108634314,1,1,'2025-11-28 19:13:44','2025-11-28 19:13:29','2025-11-28 19:13:29'),(17,24,216332211,1108634314,0,1,NULL,'2025-11-29 18:54:46','2025-11-29 18:54:46'),(18,25,216332211,1108634314,1,1,'2025-11-29 18:55:50','2025-11-29 18:55:46','2025-11-29 18:55:46'),(19,26,6972441419,1108634314,1,1,'2025-11-29 20:48:05','2025-11-29 20:47:28','2025-11-29 20:47:28'),(20,30,6972441419,1108634314,0,1,NULL,'2025-11-29 20:57:29','2025-11-29 20:57:29'),(21,29,6972441419,1108634314,0,0,NULL,NULL,'2025-11-29 21:00:32'),(22,31,825861740,1108634314,0,1,NULL,'2025-11-29 21:06:25','2025-11-29 21:06:25'),(23,32,1130220849,1108634314,0,1,NULL,'2025-12-04 10:28:36','2025-12-04 10:28:36');
/*!40000 ALTER TABLE `lesson_confirmations` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `lesson_reminders`
--

DROP TABLE IF EXISTS `lesson_reminders`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `lesson_reminders` (
  `id` int NOT NULL AUTO_INCREMENT,
  `lesson_id` int NOT NULL,
  `user_id` bigint NOT NULL,
  `reminder_time` datetime NOT NULL,
  `is_sent` tinyint(1) DEFAULT '0',
  `sent_at` timestamp NULL DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `lesson_id` (`lesson_id`),
  KEY `idx_reminder_time` (`reminder_time`),
  KEY `idx_user_sent` (`user_id`,`is_sent`),
  CONSTRAINT `lesson_reminders_ibfk_1` FOREIGN KEY (`lesson_id`) REFERENCES `lessons` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `lesson_reminders`
--

LOCK TABLES `lesson_reminders` WRITE;
/*!40000 ALTER TABLE `lesson_reminders` DISABLE KEYS */;
/*!40000 ALTER TABLE `lesson_reminders` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `lessons`
--

DROP TABLE IF EXISTS `lessons`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `lessons` (
  `id` int NOT NULL AUTO_INCREMENT,
  `student_id` bigint NOT NULL,
  `tutor_id` bigint NOT NULL,
  `subject` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT '',
  `day_of_week` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT 'Monday',
  `time_slot` varchar(10) COLLATE utf8mb4_unicode_ci DEFAULT '00:00',
  `duration_minutes` int DEFAULT '60',
  `is_recurring` tinyint(1) DEFAULT '0',
  `status` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT 'scheduled',
  `notes` text COLLATE utf8mb4_unicode_ci,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `tutor_name` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT '',
  `student_name` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT '',
  `lesson_date` date DEFAULT (curdate()),
  `lesson_time` time DEFAULT '12:00:00',
  `duration` int DEFAULT '60',
  `description` text COLLATE utf8mb4_unicode_ci,
  `is_trial` tinyint(1) DEFAULT '0',
  PRIMARY KEY (`id`),
  KEY `idx_student_tutor` (`student_id`,`tutor_id`),
  KEY `idx_day_time` (`day_of_week`,`time_slot`),
  KEY `idx_status` (`status`)
) ENGINE=InnoDB AUTO_INCREMENT=33 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `lessons`
--

LOCK TABLES `lessons` WRITE;
/*!40000 ALTER TABLE `lessons` DISABLE KEYS */;
INSERT INTO `lessons` VALUES (17,6972441419,1108634314,'','Thursday','18:30',180,0,'pending_confirmation','','2025-11-27 17:52:23','2025-11-27 17:52:49','Струмінський Захарій Володимирович','Опледко Василь Олександрович','2025-11-27','18:30:00',180,'',0),(18,6972441419,1108634314,'','Thursday','20:30',180,0,'completed','','2025-11-27 18:01:46','2025-11-27 18:02:31','Струмінський Захарій Володимирович','Опледко Василь Олександрович','2025-11-27','20:30:00',180,'',0),(19,6972441419,1108634314,'','Thursday','20:30',60,0,'completed','','2025-11-27 18:06:21','2025-11-27 18:06:56','Струмінський Захарій Володимирович','Опледко Василь Олександрович','2025-11-27','20:30:00',60,'',0),(20,986630875,1108634314,'','Thursday','20:30',60,0,'cancelled','','2025-11-27 19:10:35','2025-11-27 19:15:19','Струмінський Захарій Володимирович','Захара','2025-11-27','20:30:00',60,'',0),(21,986630875,1108634314,'','Wednesday','20:30',60,0,'completed','','2025-11-27 19:16:19','2025-11-27 19:16:52','Струмінський Захарій Володимирович','Захара','2025-12-31','20:30:00',60,'',0),(22,6972441419,986630875,'','Thursday','15:30',60,0,'completed','','2025-11-27 19:57:19','2025-11-27 19:58:37','ПІБ','Опледко Василь Олександрович','2025-11-27','15:30:00',60,'',0),(23,979876198,1108634314,'','Friday','20:30',60,0,'completed','','2025-11-28 19:11:10','2025-11-28 19:13:45','Струмінський Захарій Володимирович','Неля','2025-11-28','20:30:00',60,'',0),(24,216332211,1108634314,'','Saturday','20:30',60,0,'cancelled','','2025-11-29 18:54:18','2025-11-29 18:54:57','Струмінський Захарій Володимирович','Юра','2025-11-29','20:30:00',60,'',0),(25,216332211,1108634314,'','Saturday','20:30',180,0,'completed','','2025-11-29 18:55:30','2025-11-29 18:55:51','Струмінський Захарій Володимирович','Юра','2025-11-29','20:30:00',180,'',0),(26,6972441419,1108634314,'','Saturday','22:20',30,0,'completed','','2025-11-29 20:39:20','2025-11-29 20:48:05','Струмінський Захарій Володимирович','Захарій Володимирович','2025-11-29','22:20:00',30,'',0),(27,6972441419,1108634314,'','Saturday','22:40',180,0,'scheduled','','2025-11-29 20:42:07','2025-11-29 20:42:07','Струмінський Захарій Володимирович','Захарій Володимирович','2025-11-29','22:40:00',180,'',0),(28,6972441419,1108634314,'','Saturday','23:45',90,0,'scheduled','','2025-11-29 20:47:09','2025-11-29 20:47:09','Струмінський Захарій Володимирович','Захарій Володимирович','2025-11-29','23:45:00',90,'',0),(29,6972441419,1108634314,'','Saturday','22:30',30,0,'cancelled','','2025-11-29 20:47:55','2025-11-29 21:00:54','Струмінський Захарій Володимирович','Захарій Володимирович','2025-11-29','22:30:00',30,'',0),(30,6972441419,1108634314,'','Saturday','22:55',30,0,'cancelled','','2025-11-29 20:56:46','2025-11-29 20:57:48','Струмінський Захарій Володимирович','Захарій Володимирович','2025-11-29','22:55:00',30,'',1),(31,825861740,1108634314,'','Saturday','23:20',30,0,'cancelled','','2025-11-29 21:06:04','2025-11-29 21:06:35','Струмінський Захарій Володимирович','Камілла','2025-11-29','23:20:00',30,'',1),(32,1130220849,1108634314,'','Thursday','12:27',30,0,'completed','','2025-12-04 10:27:43','2025-12-04 10:29:12','Струмінський Захарій Володимирович','Лілія','2025-12-04','12:27:00',30,'',1);
/*!40000 ALTER TABLE `lessons` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `lessons_backup`
--

DROP TABLE IF EXISTS `lessons_backup`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `lessons_backup` (
  `id` int NOT NULL DEFAULT '0',
  `student_id` bigint NOT NULL,
  `tutor_id` bigint NOT NULL,
  `subject` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `day_of_week` enum('Понеділок','Вівторок','Середа','Четвер','П''ятниця','Субота','Неділя') COLLATE utf8mb4_unicode_ci NOT NULL,
  `time_slot` time NOT NULL,
  `duration_minutes` int DEFAULT '60',
  `is_recurring` tinyint(1) DEFAULT '0',
  `status` enum('scheduled','completed','cancelled','rescheduled') COLLATE utf8mb4_unicode_ci DEFAULT 'scheduled',
  `notes` text COLLATE utf8mb4_unicode_ci,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `lessons_backup`
--

LOCK TABLES `lessons_backup` WRITE;
/*!40000 ALTER TABLE `lessons_backup` DISABLE KEYS */;
/*!40000 ALTER TABLE `lessons_backup` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `students`
--

DROP TABLE IF EXISTS `students`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `students` (
  `id` int NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `name` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `telegram_username` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `age` int NOT NULL,
  `grade` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT '1 клас',
  `subjects` json NOT NULL,
  `services` json NOT NULL,
  `level` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `goals` text COLLATE utf8mb4_unicode_ci NOT NULL,
  `approved` tinyint(1) DEFAULT '0',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `user_id` (`user_id`),
  KEY `idx_user_id` (`user_id`),
  KEY `idx_approved_students` (`approved`)
) ENGINE=InnoDB AUTO_INCREMENT=27 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `students`
--

LOCK TABLES `students` WRITE;
/*!40000 ALTER TABLE `students` DISABLE KEYS */;
INSERT INTO `students` VALUES (15,799989851,'макс','@daylightee',18,'Студент 2-го курсу','[\"Математика\", \"Українська мова\", \"Вища математика\", \"Програмування\", \"Дошкільна освіта\"]','[\"Підготовка до НМТ\", \"Підготовка до іспитів\", \"Виконання КР\", \"Шкільна програма\", \"Виконання СР\"]','хуйовий','нема',1,'2025-10-30 12:12:22'),(18,712914529,'Олег','@UstymANDyana',15,'5 клас','[\"Математика\", \"Біологія\"]','[\"Консультація онлайн\"]','Початковий','Консультація',1,'2025-11-27 19:35:53'),(19,979876198,'Неля','@немає',50,'Дорослий','[\"Математика\", \"Англійська мова\"]','[\"Підготовка до НМТ\"]','0','200 балів нмт',1,'2025-11-28 19:06:37'),(21,216332211,'Юра','@StrumYura',10,'1 клас','[\"Математика\"]','[\"Шкільна програма\"]','Податковий','Знання',1,'2025-11-29 18:50:42'),(22,825861740,'Камілла','@miiillys',37,'Дошкільна освіта','[\"Математика\"]','[\"Консультація онлайн\"]','Початковий','~>]€]*{*|$]£{•+|+\\£]£|•|',1,'2025-11-29 21:04:53'),(24,6972441419,'Млуоптклаоаи','@xllkebab',18,'Студент','[\"Математика\"]','[\"Шкільна програма\"]','Початковий','Навчитися',1,'2025-12-04 08:35:45'),(25,1130220849,'Лілія','@lily_ustr',18,'Студент','[\"Англійська мова\", \"Математика\"]','[\"Консультація онлайн\"]','середній','вільно розмовляти з носіями мови',1,'2025-12-04 10:21:18'),(26,1670768866,'Олена','@OlKochan',18,'Студент','[\"Географія\", \"Українська мова\", \"Математика\"]','[\"Підготовка до НМТ\", \"Виконання лабораторних\"]','Середній','.',1,'2025-12-04 10:22:20');
/*!40000 ALTER TABLE `students` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `tutor_commission`
--

DROP TABLE IF EXISTS `tutor_commission`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `tutor_commission` (
  `id` int NOT NULL AUTO_INCREMENT,
  `tutor_id` bigint NOT NULL,
  `total_debt` decimal(10,2) DEFAULT '0.00',
  `total_paid` decimal(10,2) DEFAULT '0.00',
  `is_blocked` tinyint(1) DEFAULT '0',
  `last_notification` datetime DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `support_requests` int DEFAULT '0',
  PRIMARY KEY (`id`),
  UNIQUE KEY `tutor_id` (`tutor_id`),
  KEY `idx_tutor_id` (`tutor_id`),
  KEY `idx_is_blocked` (`is_blocked`)
) ENGINE=InnoDB AUTO_INCREMENT=22 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `tutor_commission`
--

LOCK TABLES `tutor_commission` WRITE;
/*!40000 ALTER TABLE `tutor_commission` DISABLE KEYS */;
INSERT INTO `tutor_commission` VALUES (1,1108634314,113.00,250.00,0,'2025-11-29 20:55:51','2025-11-27 17:05:18','2025-12-02 07:01:08',0),(5,986630875,105.00,0.00,0,'2025-11-27 21:58:37','2025-11-27 19:52:37','2025-11-27 19:58:37',0),(10,831431980,0.00,0.00,0,NULL,'2025-11-28 10:20:32','2025-11-28 10:20:49',0);
/*!40000 ALTER TABLE `tutor_commission` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `tutor_rating_summary`
--

DROP TABLE IF EXISTS `tutor_rating_summary`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `tutor_rating_summary` (
  `tutor_id` bigint NOT NULL,
  `total_ratings` int DEFAULT '0',
  `average_rating` decimal(3,2) DEFAULT '0.00',
  `rating_1_count` int DEFAULT '0',
  `rating_2_count` int DEFAULT '0',
  `rating_3_count` int DEFAULT '0',
  `rating_4_count` int DEFAULT '0',
  `rating_5_count` int DEFAULT '0',
  `last_updated` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`tutor_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `tutor_rating_summary`
--

LOCK TABLES `tutor_rating_summary` WRITE;
/*!40000 ALTER TABLE `tutor_rating_summary` DISABLE KEYS */;
INSERT INTO `tutor_rating_summary` VALUES (986630875,1,5.00,0,0,0,0,1,'2025-11-27 19:58:57'),(1108634314,13,4.46,0,1,2,0,10,'2025-12-04 10:29:21'),(6972441419,2,5.00,0,0,0,0,2,'2025-11-26 15:51:54');
/*!40000 ALTER TABLE `tutor_rating_summary` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `tutor_ratings`
--

DROP TABLE IF EXISTS `tutor_ratings`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `tutor_ratings` (
  `id` int NOT NULL AUTO_INCREMENT,
  `lesson_id` int NOT NULL,
  `student_id` bigint NOT NULL,
  `tutor_id` bigint NOT NULL,
  `rating` int NOT NULL,
  `comment` text COLLATE utf8mb4_unicode_ci,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `unique_lesson_rating` (`lesson_id`),
  KEY `idx_tutor` (`tutor_id`),
  KEY `idx_student` (`student_id`),
  KEY `idx_lesson` (`lesson_id`),
  CONSTRAINT `tutor_ratings_chk_1` CHECK (((`rating` >= 1) and (`rating` <= 5)))
) ENGINE=InnoDB AUTO_INCREMENT=17 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `tutor_ratings`
--

LOCK TABLES `tutor_ratings` WRITE;
/*!40000 ALTER TABLE `tutor_ratings` DISABLE KEYS */;
INSERT INTO `tutor_ratings` VALUES (1,7,1108634314,6972441419,5,NULL,'2025-11-26 15:50:07'),(2,8,1108634314,6972441419,5,'Чудовий урок та чудовий репетитор','2025-11-26 15:51:54'),(3,10,6972441419,1108634314,5,NULL,'2025-11-27 17:07:36'),(4,11,6972441419,1108634314,5,NULL,'2025-11-27 17:07:39'),(5,13,6972441419,1108634314,2,NULL,'2025-11-27 17:33:30'),(6,15,6972441419,1108634314,3,'Ну такий собі урок','2025-11-27 17:38:48'),(7,16,6972441419,1108634314,5,'Чудовий репетитор та чудове пояснення','2025-11-27 17:45:30'),(8,17,6972441419,1108634314,5,NULL,'2025-11-27 17:52:54'),(9,18,6972441419,1108634314,5,'Jdhxjdhdb','2025-11-27 18:02:38'),(10,19,6972441419,1108634314,5,'Йоу','2025-11-27 18:07:05'),(11,21,986630875,1108634314,3,'Дуже класний посередник між чатомгпт і мною!','2025-11-27 19:17:36'),(12,22,6972441419,986630875,5,NULL,'2025-11-27 19:58:57'),(13,23,979876198,1108634314,5,'Погано','2025-11-28 19:14:04'),(14,25,216332211,1108634314,5,'Чотко','2025-11-29 18:56:04'),(15,26,6972441419,1108634314,5,NULL,'2025-11-29 20:48:08'),(16,32,1130220849,1108634314,5,NULL,'2025-12-04 10:29:21');
/*!40000 ALTER TABLE `tutor_ratings` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `tutors`
--

DROP TABLE IF EXISTS `tutors`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `tutors` (
  `id` int NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `name` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `telegram_username` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `phone` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL,
  `subjects` json NOT NULL,
  `services` json NOT NULL,
  `age` int NOT NULL,
  `bio` text COLLATE utf8mb4_unicode_ci NOT NULL,
  `education` text COLLATE utf8mb4_unicode_ci NOT NULL,
  `experience` text COLLATE utf8mb4_unicode_ci NOT NULL,
  `photo_file_id` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `gender` enum('Чоловік','Жінка') COLLATE utf8mb4_unicode_ci NOT NULL,
  `price` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `approved` tinyint(1) DEFAULT '0',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `user_id` (`user_id`),
  KEY `idx_user_id` (`user_id`),
  KEY `idx_approved_tutors` (`approved`)
) ENGINE=InnoDB AUTO_INCREMENT=20 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `tutors`
--

LOCK TABLES `tutors` WRITE;
/*!40000 ALTER TABLE `tutors` DISABLE KEYS */;
INSERT INTO `tutors` VALUES (16,831431980,'Алвтвьул ьалаліій','@valikkqwe','Вд','[\"Біологія\", \"Хімія\", \"Інформатика\", \"Англійська мова\", \"Українська мова\", \"Географія\", \"Вища математика\", \"Програмування\", \"Фізика\", \"Математика\", \"Історія\"]','[\"Підготовка до НМТ\", \"Шкільна програма\", \"Підготовка до іспитів\", \"Виконання СР\", \"Виконання КР\", \"Виконання лабораторних\"]',52,'Врвоурут','В','600','AgACAgIAAxkBAAIK62jncHiT9_h2ohPiaBFzsnvDryQSAAIc-DEbS-85SwdUi-tYYT3-AQADAgADeAADNgQ','Чоловік','1488',1,'2025-10-09 08:21:26'),(17,1108634314,'Струмінський Захарій Володимирович','@ZakhariySt','+380686884596','[\"Математика\"]','[\"Шкільна програма\", \"Виконання СР\", \"Виконання лабораторних\", \"Виконання КР\", \"Підготовка до іспитів\", \"Підготовка до НМТ\"]',19,'Викладач математики із доволі непоганим досвідом репетиторства, було близько 5 учнів','Повна середня освіта,  1 закінчений курс ІТ спеціальності','1 рік, 5 учнів','AgACAgIAAxkBAAIPdmkoT_VtmxLLJmAYAb0tPJNBoQcdAALGDmsb_5pASaRrlHJpjLZVAQADAgADeQADNgQ','Чоловік','275',1,'2025-11-27 13:20:09');
/*!40000 ALTER TABLE `tutors` ENABLE KEYS */;
UNLOCK TABLES;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2025-12-07 20:02:21
