# ROVA release R8 rules. Keep rules are added by the module that needs them (Task 32).

# kotlinx.serialization: keep generated serializers for @Serializable classes (routes, DTOs).
-keepattributes RuntimeVisibleAnnotations,AnnotationDefault,InnerClasses,Signature
-keepclassmembers @kotlinx.serialization.Serializable class ** {
    *** Companion;
    kotlinx.serialization.KSerializer serializer(...);
}
-keepclasseswithmembers class **$$serializer { *; }
